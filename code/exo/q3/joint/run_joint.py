"""Reproducible assumption-based reference experiment; no network/installers.

Reads only local templates/config/own sources and Q1 interpolation bounds.
Read-only git rev-parse HEAD; writes only a fresh output folder. No RNG.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
os.environ.setdefault('MPLCONFIGDIR',tempfile.mkdtemp(prefix='exo-q3-mpl-'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from joint_model import joint_risk,scale_template,ideal_relief,interaction_work

def write_csv(path,rows):
    with path.open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--templates',type=Path,default=Path(__file__).with_name('grimmer-2023-templates.json'))
    ap.add_argument('--config',type=Path,default=Path(__file__).with_name('joint-cases.json'))
    args=ap.parse_args(); args.output.mkdir(parents=True,exist_ok=False)
    config=json.loads(args.config.read_text(encoding='utf-8'))
    source=json.loads(args.templates.read_text(encoding='utf-8'))
    threshold=config['threshold_Nm']; repo=Path(__file__).resolve().parents[4]
    sys.path.insert(0,str(repo/'code/exo/q1'))
    from energy_model import STAIR_W
    results=[]; waveform=[]; cases=[]
    for template in source['templates']:
        if template['joint']=='hip':
            cases.append({k:template[k] for k in ['template_id','condition_id','source_subject','side','riser_m','tread_m',
                         'stride_duration_s','cadence_risers_min','path_speed_m_s','vertical_speed_m_s']})
            cases[-1]['q1_interpolation_compatible']=STAIR_W[0]<=template['vertical_speed_m_s']<=STAIR_W[-1]
        meta={k:template[k] for k in ['joint','side','plane','positive_direction']}; meta['units']='N m'
        for person,masses in config['persons'].items():
            for state,D in [('none',0.0),('wearing_zero',config['device_mass_kg'])]:
                demand=scale_template(template['moment_Nm_kg'],body_mass_kg=masses['body_mass_kg'],load_kg=masses['load_kg'],
                    device_mass_kg=D,normalization=template['normalization'],approval_id=config['mass_scaling_approval'])
                t=template['time_s']; omega=template['angular_velocity_rad_s']; T=template['stride_duration_s']
                result=joint_risk(t,demand,[0.0]*len(t),metadata=meta,assist_metadata=meta,threshold_Nm=threshold,
                    max_gap_s=2*T/99,source_ids=['P09-problem120','S09-Grimmer2023',config['mass_scaling_approval']],
                    data_status='assumption_estimate')
                u=[ideal_relief(d,threshold_Nm=threshold) for d in demand]
                # Include all clipping breakpoints before treating ideal relief as
                # PWL. Otherwise the reference command can overassist between knots.
                ref_t=[]; ref_d=[]; ref_w=[]
                for i in range(len(t)-1):
                    cuts=[0.0]
                    if demand[i+1]!=demand[i]:
                        cuts += [(v-demand[i])/(demand[i+1]-demand[i]) for v in (-threshold,threshold)
                                 if 0 < (v-demand[i])/(demand[i+1]-demand[i]) < 1]
                    for s in sorted(cuts):
                        ref_t.append(t[i]+s*(t[i+1]-t[i])); ref_d.append(demand[i]+s*(demand[i+1]-demand[i]))
                        ref_w.append(omega[i]+s*(omega[i+1]-omega[i]))
                ref_t.append(t[-1]); ref_d.append(demand[-1]); ref_w.append(omega[-1])
                ref_u=[ideal_relief(d,threshold_Nm=threshold) for d in ref_d]
                work=interaction_work(ref_t,ref_u,ref_w)
                cmax=max(abs(v) for v in template['moment_Nm_kg'])
                row=dict(person=person,condition=template['condition_id'],source_subject=template['source_subject'],
                    side=template['side'],joint=template['joint'],state=state,
                    peak_Nm=result['peak_human_moment_Nm'],peak_excess_Nm=result['peak_excess_Nm'],
                    ratio=result['peak_ratio'],exceedance_s=result['exceedance_duration_s'],
                    excess_integral_Nm_s=result['excess_integral_Nm_s'],duration_s=T,
                    required_ideal_assist_peak_Nm=max(abs(x) for x in ref_u),
                    ideal_reference_negative_power_s=work['negative_power_duration_s'],
                    ideal_reference_positive_power_W=work['average_positive_power_W'],
                    ideal_reference_negative_work_J=work['negative_work_J'],
                    sensitivity_Nm_per_kg=cmax,
                    critical_added_load_kg=threshold/cmax-masses['body_mass_kg']-D,
                    source_vertical_speed_m_s=template['vertical_speed_m_s'],
                    q1_interpolation_compatible=STAIR_W[0]<=template['vertical_speed_m_s']<=STAIR_W[-1],
                    status='assumption_based',hardware_feasibility='unknown',fatigue_feedback='not_modelled')
                results.append(row)
                if person=='rescue' and state=='wearing_zero' and template['condition_id']=='normal' and template['source_subject']=='S01' and template['side']=='left':
                    waveform.extend(dict(joint=template['joint'],time_s=tt,phase_percent=100*tt/T,
                        total_demand_Nm=dd,ideal_required_assist_Nm=uu,ideal_human_reference_Nm=dd-uu,
                        angular_velocity_rad_s=ww) for tt,dd,uu,ww in zip(ref_t,ref_d,ref_u,ref_w))
    summary=[]
    for condition in ['low','normal','high']:
        for joint in ['hip','knee','ankle']:
            for person in config['persons']:
                for state in ['none','wearing_zero']:
                    subset=[r for r in results if (r['condition'],r['joint'],r['person'],r['state'])==(condition,joint,person,state)]
                    worst=[]
                    for subject in sorted({r['source_subject'] for r in subset}):
                        worst.append(max(r['peak_Nm'] for r in subset if r['source_subject']==subject))
                    summary.append(dict(condition=condition,joint=joint,person=person,state=state,
                        n_source_subject_means=len(worst),estimator='max of A5-right/A6-left peak per template; then median',
                        median_peak_Nm=float(np.median(worst)),min_peak_Nm=min(worst),max_peak_Nm=max(worst),
                        median_required_assist_peak_Nm=float(np.median(np.maximum(np.array(worst)-threshold,0))),
                        min_required_assist_peak_Nm=max(min(worst)-threshold,0),
                        max_required_assist_peak_Nm=max(max(worst)-threshold,0),status='assumption_based'))
    write_csv(args.output/'per-template.csv',results); write_csv(args.output/'summary.csv',summary)
    write_csv(args.output/'source-conditions.csv',cases); write_csv(args.output/'example-waveforms.csv',waveform)
    plt.rcParams.update({'font.family':'Arial','font.size':10,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    colors={'tourist':'#2878A6','rescue':'#BA5A28'}
    for metric,name,ylabel in [('peak','peak-threshold','Peak human net moment (N m)'),('required_assist_peak','assist-required','Minimum required peak assist (N m)')]:
        ymax=max(s['max_'+metric+'_Nm'] for s in summary)*1.12
        fig,axes=plt.subplots(1,3,figsize=(12.5,4.8),sharey=True)
        for ax,joint in zip(axes,['hip','knee','ankle']):
            for j,person in enumerate(config['persons']):
                for k,state in enumerate(['none','wearing_zero']):
                    data=[next(s for s in summary if (s['condition'],s['joint'],s['person'],s['state'])==(c,joint,person,state)) for c in ['low','normal','high']]
                    values=np.array([d['median_'+metric+'_Nm'] for d in data]); lo=np.array([d['min_'+metric+'_Nm'] for d in data]); hi=np.array([d['max_'+metric+'_Nm'] for d in data])
                    x=np.arange(3)+(j-.5)*.28+(k-.5)*.1
                    ax.errorbar(x,values,yerr=np.array([values-lo,hi-values]),fmt='o' if k==0 else '^',
                        color=colors[person],markerfacecolor='white' if k==0 else colors[person],capsize=3,linestyle='none',
                        label=person.title()+(' / no device' if k==0 else ' / worn, zero assist'))
            if metric=='peak': ax.axhline(threshold,color='#444444',ls='--',label='Problem threshold: 120 N m')
            ax.set(title=joint.title(),xticks=np.arange(3),xticklabels=['0.10 m','0.17 m','0.24 m'],xlabel='Source stair riser (tread 0.29 m)',ylim=(0,max(1.0,ymax)))
            ax.grid(axis='y',alpha=.2)
        axes[0].set_ylabel(ylabel); handles,labels=axes[0].get_legend_handles_labels()
        fig.legend(handles,labels,loc='upper center',ncol=3,fontsize=9,bbox_to_anchor=(.5,.92))
        fig.suptitle('Assumption-based stair estimates' if metric=='peak' else 'Algebraic assist requirements; hardware capability unverified',y=.99)
        fig.text(.02,.015,'Points: median of 12 source subject-mean templates; whiskers: min-max, not CI. Each template uses the larger left/right peak.\nFixed-shape mass scaling approved 2026-12-02. Preferred source pace; no fatigue or full-route claim.',fontsize=8)
        fig.subplots_adjust(top=.73,bottom=.22,wspace=.1)
        for ext in ['pdf','png']: fig.savefig(args.output/(name+'.'+ext),dpi=300,facecolor='white')
        plt.close(fig)
    fig,axes=plt.subplots(3,1,figsize=(9.5,7),sharex=True,sharey=True)
    for ax,joint in zip(axes,['hip','knee','ankle']):
        rows=[r for r in waveform if r['joint']==joint]; x=[r['phase_percent'] for r in rows]
        ax.plot(x,[r['total_demand_Nm'] for r in rows],color=colors['rescue'],label='Worn demand, no assist')
        ax.plot(x,[r['ideal_human_reference_Nm'] for r in rows],color=colors['tourist'],ls='--',label='Unconstrained algebraic reference')
        ax.axhline(threshold,color='#444444',ls=':'); ax.axhline(-threshold,color='#444444',ls=':')
        ax.set_ylabel(joint.title()+' (N m)'); ax.grid(alpha=.2)
    axes[0].legend(loc='upper right',fontsize=9); axes[-1].set_xlabel('Source gait cycle (%)')
    fig.suptitle('Illustration: rescue, 0.17 m riser, source S01/A6-left')
    fig.text(.02,.015,'Clipping is an assist requirement, not measured device performance. Negative-work phases and motor limits require separate checks.',fontsize=8)
    fig.subplots_adjust(top=.93,bottom=.10,hspace=.1)
    for ext in ['png','pdf']: fig.savefig(args.output/('waveform-reference.'+ext),dpi=300,facecolor='white')
    plt.close(fig)
    (args.output/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
    report=dict(base_commit=subprocess.run(['git','rev-parse','HEAD'],cwd=repo,text=True,capture_output=True,check=True).stdout.strip(),
                python=platform.python_version(),packages={'numpy':np.__version__,'matplotlib':matplotlib.__version__},
                source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')},
                template_sha256=hashlib.sha256(args.templates.read_bytes()).hexdigest(),
                source_files=source['sources'],rows=len(results),summary_rows=len(summary),
                q1_vertical_speed_compatible_source_templates=sum(c['q1_interpolation_compatible'] for c in cases),
                source_timing_cases=len(cases),random_seed=None,
                validation_scope='software/PWL arithmetic and literature-template scenario; no device or human validation',
                scope='stairs only; source h=.10/.17/.24,tread=.29,preferred pace; no interpolation to shared h=.15,d=.30/60,80 per min',
                missing=['joint actuator coverage','torque/speed/power/rate limits','delivered torque trajectories','fatigue dependence','Q2 route gait mapping','ramp kinetic templates'])
    (args.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    snapshots=args.output/'source'; snapshots.mkdir()
    for p in Path(__file__).parent.glob('*.py'): (snapshots/p.name).write_bytes(p.read_bytes())
    print(json.dumps({'rows':len(results),'summaries':len(summary),'source_templates':len(source['templates'])}))

if __name__=='__main__': main()
