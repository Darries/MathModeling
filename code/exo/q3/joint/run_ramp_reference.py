"""Repeat the 5-degree, 1 m/s literature-template comparison from local data."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import tempfile

import numpy as np

os.environ.setdefault('MPLCONFIGDIR', tempfile.mkdtemp(prefix='exo-q3-ramp-'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from joint_model import joint_risk, scale_template, template_domain


def write_rows(path, rows):
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    folder = Path(__file__).parent
    source_path = folder/'ramps-5deg-templates.json'
    source = json.loads(source_path.read_text(encoding='utf-8'))
    cases_path = folder/'joint-cases.json'
    cases = json.loads(cases_path.read_text(encoding='utf-8'))
    threshold = cases['threshold_Nm']
    rows, summary = [], []
    for template in source['templates']:
        condition = dict(kind='ramp', slope_deg=template['slope_deg'], path_speed_m_s=template['path_speed_m_s'])
        requested = dict(kind='ramp', slope_deg=5, path_speed_m_s=1.0)
        if not template_domain(requested, condition)['supported']:
            raise ValueError('The template does not match the 5-degree source condition')
        c = template['source_x_sagittal_Nm_kg']
        peak_per_kg = max(abs(x) for x in c)
        duration = template['stride_mean_s']
        time = np.linspace(0, duration, len(c)).tolist()
        metadata = dict(joint=template['joint'], side=template['side'], plane='sagittal',
                        positive_direction='source recorded sagittal component X', units='N m')
        for person, masses in cases['persons'].items():
            for state, device_mass in [('none', 0), ('wearing_zero', cases['device_mass_kg'])]:
                demand = scale_template(c, body_mass_kg=masses['body_mass_kg'],load_kg=masses['load_kg'],
                         device_mass_kg=device_mass, normalization='unloaded_body_mass', approval_id=cases['mass_scaling_approval'])
                metric = joint_risk(time,demand,[0]*len(c),metadata=metadata,assist_metadata=metadata,
                         threshold_Nm=threshold,max_gap_s=2*duration/(len(c)-1),data_status='assumption_estimate',
                         source_ids=['S12-Reznick2021-figshare-v1','P09-problem120',cases['mass_scaling_approval']])
                assert abs(metric['peak_human_moment_Nm'] - peak_per_kg*(sum(masses.values())+device_mass))<1e-10
                rows.append(dict(subject=template['subject'], joint=template['joint'], side=template['side'],
                            person=person,state=state,peak_Nm=metric['peak_human_moment_Nm'],
                            peak_excess_Nm=metric['peak_excess_Nm'],exceedance_duration_s=metric['exceedance_duration_s'],
                            source_strides=template['n_source_strides'],status='assumption_based'))
    subjects = sorted({r['subject'] for r in rows})
    assert len(subjects)==10 and len(rows)==240
    fig, ax = plt.subplots(figsize=(8.0,4.7))
    plt.rcParams.update({'font.family':'Arial','pdf.fonttype':42})
    for j,joint in enumerate(['hip','knee','ankle']):
        for p, person in enumerate(cases['persons']):
            for s, state in enumerate(['none','wearing_zero']):
                by_subject = [max(r['peak_Nm'] for r in rows if (r['subject'],r['joint'],r['person'],r['state']) ==
                                  (subject,joint,person,state)) for subject in subjects]
                low, med, high = min(by_subject), float(np.median(by_subject)), max(by_subject)
                summary.append(dict(joint=joint,person=person,state=state,subject_mean_templates=len(by_subject),
                               median_peak_Nm=med,min_peak_Nm=low,max_peak_Nm=high,
                               above_threshold_count=sum(peak>threshold for peak in by_subject)))
                color = ['#2878A6','#BA5A28'][p]
                ax.errorbar(j+(p-.5)*.35+(s-.5)*.12,med,yerr=[[med-low],[high-med]],
                            fmt=['o','^'][s],color=color,markerfacecolor='white' if s==0 else color,
                            capsize=3,linestyle='none',label=(person.title() + [' / no device',' / worn, zero assist'][s]) if j==0 else None)
    ax.axhline(threshold,color='#444444',ls='--',label='Problem threshold: 120 N m')
    ax.set(xticks=[0,1,2],xticklabels=['Hip','Knee','Ankle'],ylim=(0,max(threshold,max(r['max_peak_Nm'] for r in summary))*1.13),
           ylabel='Peak absolute human net moment (N m)',title='5° uphill at 1 m/s: assumption-based reference')
    ax.legend(loc='upper left',fontsize=8,ncol=2)
    ax.grid(axis='y',alpha=.2)
    ax.spines[['top','right']].set_visible(False)
    fig.subplots_adjust(bottom=.2, left=.12, right=.98)
    fig.text(.12,.045,'10 source participants. Median and min–max of each participant’s larger side peak.\nSource treadmill condition and fixed-shape mass transfer. No active torque inferred.',fontsize=8)
    args.output.mkdir(parents=True,exist_ok=False)
    write_rows(args.output/'per-template.csv',rows)
    write_rows(args.output/'summary.csv',summary)
    for ext in ['png','pdf']:
        fig.savefig(args.output/f'ramp-peak-threshold.{ext}',dpi=300,facecolor='white')
    evidence = dict(rows=len(rows),summary_rows=len(summary),source_doi=source['doi'],
                    python=platform.python_version(),numpy=np.__version__,matplotlib=matplotlib.__version__,
                    sha256={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in
                            [source_path,cases_path,Path(__file__),folder/'joint_model.py']})
    (args.output/'report.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(evidence))


if __name__=='__main__':
    main()
