"""Separate source-device peak screens, never modify Q1 config or source mass.

Read local data/JSON; write a new output folder and Matplotlib temp cache only.
Reported peaks are relaxed necessary checks. Constant peak bounds ignore real
torque-speed, heating, phase and bandwidth; a pass is NOT a safety guarantee.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import tempfile
os.environ.setdefault('MPLCONFIGDIR',tempfile.mkdtemp(prefix='exo-q3-ref-'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from joint_model import scale_template,feasible_assist

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args(); args.output.mkdir(parents=True,exist_ok=False)
    folder=Path(__file__).parent
    source=json.loads((folder/'grimmer-2023-templates.json').read_text())
    config=json.loads((folder/'joint-cases.json').read_text())
    devices=json.loads((folder/'device-references.json').read_text())
    rows=[]
    for device in devices['devices']:
        for template in source['templates']:
            for person,body in config['persons'].items():
                demand=scale_template(template['moment_Nm_kg'],body_mass_kg=body['body_mass_kg'],load_kg=body['load_kg'],
                    device_mass_kg=device['worn_mass_kg'],normalization='unloaded_body_mass',approval_id=config['mass_scaling_approval'])
                lo,hi=device['bounds_Nm'][template['joint']]
                commands=[]; feasible=[]
                for d in demand:
                    check=feasible_assist(d,threshold_Nm=config['threshold_Nm'],lower_Nm=lo,upper_Nm=hi)
                    feasible.append(check['feasible'])
                    commands.append(check['command_Nm'] if check['feasible'] else min(max(d,lo),hi))
                residual=max(abs(d-u) for d,u in zip(demand,commands))
                rows.append(dict(device=device['id'],person=person,condition=template['condition_id'],source_subject=template['source_subject'],
                    joint=template['joint'],side=template['side'],device_mass_kg=device['worn_mass_kg'],
                    unassisted_peak_Nm=max(abs(d) for d in demand),screen_reference_peak_Nm=residual,
                    residual_excess_Nm=max(0,residual-config['threshold_Nm']),required_command_peak_Nm=max(abs(u) for u in commands),
                    all_sampled_peak_constraints_satisfied=all(feasible),
                    result_scope='optimistic peak-only reference, not demonstrated device/phase feasibility'))
    with (args.output/'device-reference-results.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=[]
    for device in devices['devices']:
        for person in config['persons']:
            for condition in ['low','normal','high']:
                for joint in ['hip','knee','ankle']:
                    chosen=[r for r in rows if (r['device'],r['person'],r['condition'],r['joint'])==(device['id'],person,condition,joint)]
                    summary.append(dict(device=device['id'],person=person,condition=condition,joint=joint,
                        worst_unassisted_peak_Nm=max(r['unassisted_peak_Nm'] for r in chosen),
                        worst_screen_reference_peak_Nm=max(r['screen_reference_peak_Nm'] for r in chosen),
                        worst_residual_excess_Nm=max(r['residual_excess_Nm'] for r in chosen),
                        all_templates_pass_peak_screen=all(r['all_sampled_peak_constraints_satisfied'] for r in chosen)))
    with (args.output/'device-reference-summary.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    plt.rcParams.update({'font.family':'Arial','font.size':10,'pdf.fonttype':42})
    fig,axes=plt.subplots(1,2,figsize=(11,4.8),sharey=True)
    for ax,person in zip(axes,config['persons']):
        for i,(device,color,marker) in enumerate(zip(devices['devices'],['#2878A6','#BA5A28','#397F58'],['o','s','^'])):
            values=[next(r['worst_screen_reference_peak_Nm'] for r in summary if
                (r['device'],r['person'],r['condition'],r['joint'])==(device['id'],person,'normal',joint)) for joint in ['hip','knee','ankle']]
            ax.scatter([j+(i-1)*.16 for j in range(3)],values,color=color,marker=marker,label=device['name'],s=45)
        ax.axhline(120,color='#444444',ls='--'); ax.set(title=person.title()+' / 0.17 m source riser',xticks=range(3),xticklabels=['Hip','Knee','Ankle'],ylim=(0,230))
        ax.grid(axis='y',alpha=.2); ax.spines[['top','right']].set_visible(False)
    axes[0].set_ylabel('Remaining peak under amplitude-only reference (N m)')
    handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='upper center',ncol=1,fontsize=9,bbox_to_anchor=(.5,.91))
    fig.suptitle('Public device references: optimistic peak-capability screen',y=.99)
    fig.text(.02,.015,'Each reference uses its own reported worn mass. Hip-only case credits no unverified hip torque.\nPassing this relaxed screen does not verify torque-speed, timing, negative work, comfort, battery or outdoor safety.',fontsize=8)
    fig.subplots_adjust(top=.68,bottom=.2,wspace=.12)
    for ext in ['png','pdf']:fig.savefig(args.output/('device-reference-screen.'+ext),dpi=300,facecolor='white')
    report=dict(rows=len(rows),summary_rows=len(summary),sources=devices,
        sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [folder/'joint_model.py',folder/'check_device_references.py',folder/'device-references.json']},
        assumptions='user-approved fixed-shape mass scaling; device-specific mass only in separately named reference cases',
        limitation='peak only, necessary not sufficient; failure rules out these fixed-shape constraints; pass remains conditional')
    (args.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    snapshots=args.output/'source';snapshots.mkdir()
    for name in ['joint_model.py','check_device_references.py']:
        (snapshots/name).write_bytes((folder/name).read_bytes())
    print(json.dumps({'rows':len(rows),'summary_rows':len(summary)}))

if __name__=='__main__':main()
