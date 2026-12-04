"""Extract numeric data only from the three author-published MATLAB v5 files.

Read-only scipy.io.loadmat(variable_names=['data']); never execute MATLAB code
or deserialize the opaque MATLAB function workspace. Writes one new JSON file.
Source: Grimmer et al. (2023) PLOS ONE 18:e0294161, S1/S2/S3 Data, CC BY.
"""
import argparse
import hashlib
import json
from math import hypot
from pathlib import Path

import numpy as np
from scipy.io import loadmat

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source-dir',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    if args.output.exists(): raise FileExistsError(args.output)
    sources=[]; templates=[]
    for suffix,condition,height in [('002','low',.10),('003','normal',.17),('004','high',.24)]:
        path=args.source_dir/f'Grimmer2023-s{suffix}.mat'
        data=loadmat(path,simplify_cells=True,variable_names=['data'])['data']
        sources.append(dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            url='https://journals.plos.org/plosone/article/file?id=10.1371%2Fjournal.pone.0294161.s'+suffix+'&type=supplementary'))
        for stride,side in [('stride5','right'),('stride6','left')]:
            source=data[condition]['ascent'][stride]
            for subject in range(12):
                duration=float(source['Duration_stride']['subj_mean'][subject])
                if not np.isfinite(duration) or duration<=0: raise ValueError('Missing stride duration')
                for joint,key,direction in [('hip','hip','flexion'),('knee','kne','extension'),('ankle','ank','dorsiflexion')]:
                    moment=np.asarray(source['M'+key]['subj_mean'][subject],dtype=float)
                    omega=np.asarray(source['AV'+key]['subj_mean'][subject],dtype=float)
                    if moment.shape!=(100,) or omega.shape!=(100,) or not np.isfinite(moment).all() or not np.isfinite(omega).all():
                        raise ValueError(f'Invalid or missing data: {condition}/{stride}/{subject}/{joint}')
                    templates.append(dict(template_id=f'{condition}-S{subject+1:02d}-{side}-{joint}',
                        condition_id=condition,source_subject=f'S{subject+1:02d}',
                        joint=joint,side=side,plane='sagittal',positive_direction=direction,
                        source_stride=stride,source_variable=f'data.{condition}.ascent.{stride}.M{key}.subj_mean',
                        source_row_1_based=subject+1,normalization='unloaded_body_mass',
                        source_person_mass_kg=float(data['info']['subjects_mass'][subject]),
                        riser_m=height,tread_m=.29,stride_duration_s=duration,
                        cadence_risers_min=120/duration,path_speed_m_s=2*hypot(height,.29)/duration,
                        vertical_speed_m_s=2*height/duration,
                        speed_status='source preferred pace; 2 risers/stride geometry descriptor',
                        time_s=np.linspace(0,duration,100).tolist(),moment_Nm_kg=moment.tolist(),
                        angular_velocity_rad_s=omega.tolist()))
    result=dict(source_title='Grimmer et al. 2023, S1/S2/S3 Data',doi='10.1371/journal.pone.0294161',
                license='CC BY 4.0 attribution; see source publication and TUdatalib',
                source_documentation='Darmstadt Documentation v1.0, 2023-05-25, pp3-6,18-24',
                selection='Ascent A5 right and A6 left; 12 subject-mean curves, not individual raw strides',
                timing='100 source points placed uniformly from 0 to subject mean stride duration',
                filtering='No additional filtering or smoothing; source excluded 95 implausible strides',
                sources=sources,templates=templates)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8',newline='\n') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(dict(templates=len(templates),source_files=len(sources),output=str(args.output))))

if __name__=='__main__': main()
