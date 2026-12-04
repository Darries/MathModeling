"""Extract Reznick et al. CC0 upper ramp data at s1/i5 from public HDF5 ranges."""
import hashlib
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen

import h5py
import numpy as np

work = Path(__file__).resolve().parent
source_url = 'https://ndownloader.figshare.com/files/28998063'
source_bytes = 1532987696
cache = work / 'evidence/umich-range-cache'
cache.mkdir(parents=True, exist_ok=True)
block_size = 1048576


class PublicRanges(io.RawIOBase):
    def __init__(self):
        self.position = 0
        self.downloaded = 0
        self.blocks = {}

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.position

    def seek(self, offset, whence=0):
        origin = (0, self.position, source_bytes)[whence]
        self.position = origin + offset
        if self.position < 0:
            raise ValueError('Negative seek')
        return self.position

    def read(self, size=-1):
        if size < 0:
            raise ValueError('Full file reads are disabled')
        remaining = min(size, source_bytes - self.position)
        chunks = []
        while remaining > 0:
            start = self.position // block_size * block_size
            end = min(start + block_size, source_bytes) - 1
            count = end - start + 1
            target = cache / f'{start}-{end}.bin'
            if not target.exists():
                if self.downloaded + count > 64 * block_size:
                    raise ValueError('64 MiB transfer limit reached')
                request = Request(source_url, headers={'Range': f'bytes={start}-{end}'})
                with urlopen(request, timeout=20) as response:
                    expected = f'bytes {start}-{end}/{source_bytes}'
                    if response.status != 206 or response.headers.get('Content-Range') != expected:
                        raise ValueError('Server did not return the exact requested range')
                    data = response.read(count + 1)
                if len(data) != count:
                    raise ValueError('Range byte count mismatch')
                target.write_bytes(data)
                self.downloaded += count
            data = target.read_bytes()
            if len(data) != count:
                raise ValueError('Cached block length mismatch')
            self.blocks[start] = dict(start=start, end=end, sha256=hashlib.sha256(data).hexdigest())
            offset = self.position - start
            take = min(remaining, count - offset)
            chunks.append(data[offset:offset + take])
            self.position += take
            remaining -= take
        return b''.join(chunks)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


remote = PublicRanges()
templates = []
coverage = []
try:
    with h5py.File(remote, 'r') as source:
        for subject, group in source['Normalized'].items():
            path = 'Walk/s1/i5'
            trial = group[path]
            details = trial['events/StrideDetails'][:].T
            if details.ndim != 2 or details.shape[1] != 4:
                raise ValueError(f'Unexpected stride metadata shape for {subject}')
            assert np.isin(details[:, 3], [1, 2]).all()
            assert np.all(details[:, 2] > 0)
            assert np.all(details[:, 1] - details[:, 0] == details[:, 2])
            moments = {}
            for joint in ('Hip','Knee','Ankle'):
                field = f'jointMoments/{joint}Moment'
                moment = trial[field][:]
                assert moment.shape == (len(details), 3, 150)
                moments[joint] = moment[:, 0, :]
            # Keep the cohort identical across the three joints for each side.
            valid = np.logical_and.reduce([np.isfinite(x).all(axis=1) for x in moments.values()])
            for side, side_code in [('left', 1), ('right', 2)]:
                source_side = details[:, 3] == side_code
                selected = source_side & valid
                count = int(selected.sum())
                if not count:
                    raise ValueError(f'No complete stride for {subject}: {side}')
                coverage.append(dict(subject=subject, side=side, retained=count,
                                     excluded_rows_1based=(np.flatnonzero(source_side & ~valid)+1).tolist()))
                for joint, moment in moments.items():
                    field = f'jointMoments/{joint}Moment'
                    sagittal = moment[selected]
                    templates.append(dict(subject=subject, side=side, joint=joint.lower(),
                        slope_deg=5, path_speed_m_s=1.0, n_source_strides=count,
                        stride_mean_s=float(details[selected, 2].mean()/100),
                        source_field=f'/Normalized/{subject}/{path}/{field}',
                        source_x_sagittal_Nm_kg=sagittal.mean(axis=0).tolist()))
            print(subject, len(details), 'source strides,', int(valid.sum()), 'complete', flush=True)
finally:
    with (work/'evidence/ramps-extraction-activity.json').open('w', encoding='utf-8') as stream:
        json.dump(dict(url=source_url, whole_file_md5_verified=False, transfer_bytes=remote.downloaded,
                       blocks=list(remote.blocks.values()), numpy=np.__version__, h5py=h5py.__version__),stream,indent=2)

assert len(templates) == 60
result = dict(doi='10.6084/m9.figshare.14558184.v1', license='CC0',
    condition='Slope 5 deg, speed 1 m/s, study treadmill',
    source_version='Normalized Dataset v1', aggregation='60 subject-side-joint means, calculated without smoothing',
    component='Vicon Plug-in Gait X component, sagittal. Stored source sign retained. Used for absolute peak only.',
    coverage=coverage, templates=templates)
with (work/'evidence/ramps-5deg-templates.json').open('x', encoding='utf-8') as stream:
    json.dump(result,stream,indent=2)
print(f'Extracted {len(templates)} curves')
