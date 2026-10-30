#!/usr/bin/env python3
"""Render SCP revision figures from immutable primary evidence; no analysis refit."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/reproduced/figures'
SOURCES = ['results/authoritative/typed_results.json',
           'data/derived/automatic_upl_labels_primary.json']
ROWS = json.loads((ROOT / SOURCES[0]).read_text())['rows']
LABELS = json.loads((ROOT / SOURCES[1]).read_text())
COLORS = ['#0072B2', '#A54D00']
plt.rcParams.update({'font.size': 10, 'font.family': 'DejaVu Sans',
                     'pdf.fonttype': 42, 'ps.fonttype': 42,
                     'svg.fonttype': 'none', 'svg.hashsalt': 'distrotest-scp-major-revision', 'axes.spines.top': False,
                     'axes.spines.right': False, 'figure.facecolor': 'white',
                     'axes.facecolor': 'white', 'savefig.facecolor': 'white'})
manifest = {'sources': {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCES},
            'software': {'matplotlib': matplotlib.__version__},
            'transformation': 'Counts and typed estimates only; percentages = 100 * point; no refit.',
            'figures': {}}

def save(fig, name, description, data):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.canvas.draw()
    for fmt in ('pdf', 'svg', 'png'):
        metadata = {'Creator': 'Matplotlib', 'CreationDate': None, 'ModDate': None} if fmt == 'pdf' else ({'Date': None} if fmt == 'svg' else {})
        fig.savefig(OUT / f'{name}.{fmt}', dpi=600, metadata=metadata)
    manifest['figures'][name] = {'description': description, 'data': data,
                                  'width_inches': fig.get_figwidth(), 'height_inches': fig.get_figheight(),
                                  'png_dpi': 600, 'baseline': 0, 'color_redundancy': 'Labels and distinct markers or hatching'}
    plt.close(fig)

states = ['U_TEST_ENTRYPOINT_RESOLVED', 'U_TEST_ASSETS_ONLY', 'U_NO_TEST_CAPABILITY_RESOLVED', 'U_UNRESOLVED']
labels = ['Executable entrypoint', 'Test assets only', 'No supported capability resolved', 'Unresolved']
fig, ax = plt.subplots(figsize=(7.1, 3.25), layout='constrained')
y = np.arange(4)
data = {}
for i, distro in enumerate(('debian', 'fedora')):
    counts = Counter(r['state'] for r in LABELS['u'] if r['distribution'] == distro)
    assert sum(counts.values()) == 200
    values = [counts[s] for s in states]
    data[distro] = dict(zip(states, values))
    bars = ax.barh(y + (i-.5)*.34, np.array(values)/2, height=.31,
                   label=distro.title(), color=COLORS[i], hatch='' if i==0 else '///',
                   edgecolor='white', linewidth=0)
    ax.bar_label(bars, labels=[f'{v} ({v/2:.1f}%)' for v in values], padding=4, fontsize=9)
ax.set(yticks=y, yticklabels=labels, xlabel='Share of 200 sampled observations (%)', xlim=(0, 62))
ax.invert_yaxis(); ax.legend(loc='lower center', bbox_to_anchor=(.5, 1.01), ncol=2, frameon=False); ax.set_axisbelow(True); ax.grid(axis='x', alpha=.18)
save(fig, 'scp_u_coverage', 'Four U states; unresolved cases account for nearly half of each sample. Raw n=200 per distribution.', data)

for panel, name, metrics, descriptions in [
 ('RQ1','scp_rq1',['record_retrievability','conditional_positive_evidence','overall_positive_evidence'],
  ['Exact record retrieved','Positive | U entrypoint + usable log','Positive | all U entrypoints']),
 ('RQ2','scp_rq2',['P_TEST_DECLARED','P_NO_CONVENTIONAL_TEST_DECLARATION_RESOLVED'],
  ['Declared intent','No conventional declaration'])]:
    fig, ax = plt.subplots(figsize=(7.1, 3.1 if panel=='RQ1' else 2.7), layout='constrained')
    data=[]
    for i, distro in enumerate(('debian','fedora')):
        for j, metric in enumerate(metrics):
            r=next(r for r in ROWS if r['panel']==panel and r['distribution']==distro and r['metric']==metric and r.get('analysis','revised_primary')=='revised_primary')
            p=100*r['point']; lo,hi=[100*v for v in r['interval']]; yy=j+(i-.5)*.25
            ax.errorbar(p, yy, xerr=[[p-lo],[hi-p]], fmt='o' if i==0 else 's', color=COLORS[i], capsize=3,
                        label=distro.title() if j==0 else None, markersize=6)
            ax.text(104, yy, f"{r['count']}/{r['denominator']}   {p:.1f}%", va='center', fontsize=9, color=COLORS[i])
            data.append(r)
    ax.set(yticks=np.arange(len(metrics)), yticklabels=descriptions, xlim=(-2,135),
           xticks=[0,25,50,75,100], xlabel='Design-weighted estimate (%) with 95% interval')
    ax.invert_yaxis();ax.set_axisbelow(True);ax.grid(axis='x',alpha=.18)
    ax.legend(loc='lower center', bbox_to_anchor=(.5, 1.01), ncol=2, frameon=False); ax.spines['bottom'].set_bounds(0,100)
    save(fig,name,'Weighted estimates; labels are raw numerator/denominator. RQ2 Fedora zero uses unweighted Wilson uncertainty.',data)

# Derive all paired states from frozen labels and frozen sample; do not hardcode results.
sample=json.loads((ROOT/'data/manifests/sample_revision.json').read_text())
projects=sample.get('selected',sample.get('projects',[]))
# The corrected sample uses selected_projects.
if not projects: projects=sample.get('selected_projects',[])
lookup={(r['canonical_upstream'],r['distribution']):r['state'] for r in LABELS['l']}
paired=Counter()
usable={'L_POSITIVE_EXECUTION_EVIDENCE','L_NO_POSITIVE_EXECUTION_EVIDENCE','L_ZERO_TEST_EXECUTION_EVIDENCE'}
positive='L_POSITIVE_EXECUTION_EVIDENCE'
positive='L_EXECUTION_EVIDENCED'
usable={'L_EXECUTION_EVIDENCED','L_ZERO_TEST_EXECUTION_EVIDENCED','L_NO_POSITIVE_EXECUTION_EVIDENCE'}
for p in projects:
    if p.get('stratum') not in ('same_version','same_upstream_version','C2V'): continue
    cid=p['canonical_upstream']; a=lookup[(cid,'debian')]; b=lookup[(cid,'fedora')]
    if a not in usable or b not in usable: continue
    paired[('both' if a==positive and b==positive else 'Debian only' if a==positive else 'Fedora only' if b==positive else 'neither')]+=1
assert dict(paired)=={'both':17,'Debian only':4,'Fedora only':3,'neither':29}, (paired,list(sample),positive)
# Exact-primary-archive subset: same rule, restricted to byte-identical selected archives.
C2A=json.loads((ROOT/'data/manifests/c2a_primary_archive.json').read_text())['rows']
exact={r['canonical_upstream'] for r in C2A if r['state']=='C2A_EXACT'}
paired_exact=Counter()
for p in projects:
    cid=p['canonical_upstream']
    if cid not in exact: continue
    a=lookup[(cid,'debian')]; b=lookup[(cid,'fedora')]
    if a not in usable or b not in usable: continue
    paired_exact[('both' if a==positive and b==positive else 'Debian only' if a==positive else 'Fedora only' if b==positive else 'neither')]+=1
RESULTS=json.loads((ROOT/'results/authoritative/scientific_results_primary.json').read_text())
rq3,c2a=RESULTS['rq3'],RESULTS['c2a']
assert sum(paired_exact.values())==c2a['strict_exact_primary_artifact_projects']==37
assert paired_exact['Debian only']+paired_exact['Fedora only']==c2a['directional_discordance_count']
fig,axes=plt.subplots(1,2,figsize=(7.1,3.4),layout='constrained')
panels=[(axes[0],paired,'Same version',rq3['discordance_project_bootstrap_ci'],rq3['paired_difference_project_bootstrap_ci'],
         rq3['paired_positive_prevalence_difference_fedora_minus_debian']),
        (axes[1],paired_exact,'Identical selected archive',c2a['discordance_project_bootstrap_ci'],c2a['paired_difference_project_bootstrap_ci'],
         c2a['paired_positive_prevalence_difference_fedora_minus_debian'])]
for ax,counts,title,dci,pci,diff in panels:
    n=sum(counts.values())
    cells=[[counts['both'],counts['Debian only']],[counts['Fedora only'],counts['neither']]]
    shade=[['#D9D9D9','#F2C9A8'],['#F2C9A8','#D9D9D9']]
    for r in range(2):
        for c in range(2):
            ax.add_patch(plt.Rectangle((c,1-r),1,1,facecolor=shade[r][c],edgecolor='white',linewidth=2,
                                       hatch='' if r==c else '//'))
            ax.text(c+.5,1.5-r,str(cells[r][c]),ha='center',va='center',fontsize=17,fontweight='bold',color='#18232D')
    ax.set(xlim=(0,2),ylim=(0,2),xticks=[.5,1.5],xticklabels=['positive','not positive'],
           yticks=[1.5,.5],yticklabels=['positive','not\npositive'],aspect='equal')
    ax.set_xlabel('Fedora log',fontsize=11); ax.set_ylabel('Debian log',fontsize=11)
    ax.xaxis.set_label_position('top'); ax.xaxis.tick_top(); ax.tick_params(length=0,labelsize=11)
    for s in ax.spines.values(): s.set_visible(False)
    disc=counts['Debian only']+counts['Fedora only']
    ax.set_title(f'{title} (n={n})',fontsize=11.5,pad=4,loc='center',y=-.14)
    m=lambda v,sign='': f'{v:{sign}.1f}'.replace('-','\u2212')
    ax.text(1,-.5,f'Discordant {disc}/{n} ({100*disc/n:.1f}%; 95% CI {100*dci[0]:.1f}–{100*dci[1]:.1f})\n'
                    f'Fedora \u2212 Debian {m(100*diff,"+")} pts ({m(100*pci[0])} to {m(100*pci[1])})',
            ha='center',va='top',fontsize=10.5,color='#18232D')
save(fig,'scp_rq3','Primary paired evidence labels as 2x2 matrices for strict same-version and identical-archive pairs; hatched cells are directional disagreements; intervals are project-bootstrap 95%. Neither-positive does not establish non-execution.',
     {'same_version':dict(paired),'identical_archive':dict(paired_exact)})
manifest['sources']['data/manifests/c2a_primary_archive.json']=hashlib.sha256((ROOT/'data/manifests/c2a_primary_archive.json').read_bytes()).hexdigest()
manifest['sources']['results/authoritative/scientific_results_primary.json']=hashlib.sha256((ROOT/'results/authoritative/scientific_results_primary.json').read_bytes()).hexdigest()
manifest['sources']['data/manifests/sample_revision.json']=hashlib.sha256((ROOT/'data/manifests/sample_revision.json').read_bytes()).hexdigest()
(OUT/'scp_figure_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
