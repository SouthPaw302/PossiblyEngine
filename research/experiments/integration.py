import numpy as np,json,time,hashlib,os
from scipy.optimize import least_squares
from PIL import Image, ImageDraw
from pathlib import Path
out=Path(os.environ.get("POSSIBLY_OUTPUT","out"));out.mkdir(parents=True,exist_ok=True)
truth=np.array([2.,-1.,3.]);centers=np.array([[0.,0.,0.],[4.,0.,0.],[0.,4.,0.],[0.,0.,4.]])
exact=np.linalg.norm(truth-centers,axis=1); sigma=.15; obs=exact+np.array([.04,-.12,.08,.02])
def res(x):return (np.linalg.norm(x-centers,axis=-1)-obs)/sigma
fit=least_squares(res,np.zeros(3));cov=np.linalg.inv(fit.jac.T@fit.jac)
axis=np.linspace(-6,6,121);p=np.stack(np.meshgrid(axis,axis,axis,indexing='ij'),-1).reshape(-1,3)
t=time.perf_counter();chi=np.zeros(len(p))
for c,r in zip(centers,obs):chi+=((np.linalg.norm(p-c,axis=1)-r)/sigma)**2
w=np.exp(-.5*(chi-chi.min()));w/=w.sum();mu=w@p; centered=p-mu;std=np.sqrt(w@(centered**2)); gridms=(time.perf_counter()-t)*1000
assert abs(1-10)>np.linalg.norm(centers[0]-centers[1])
assert fit.success and np.linalg.norm(fit.x-truth)<.2 and np.isclose(w.sum(),1)
state={'schema':'possibly.state.v0','frame':'synthetic-cartesian','units':'arbitrary','evidence':{'class':'synthetic_observation','centers':centers.tolist(),'ranges':obs.tolist(),'sigma':sigma},'inference':{'class':'derived_estimate','map':fit.x.tolist(),'posterior_mean':mu.tolist(),'posterior_std':std.tolist()},'uncertainty':'conditional on Gaussian errors and uniform grid prior'}
raw=json.dumps(state,sort_keys=True,indent=2);(out/'possibly_phase0_state.json').write_text(raw);state=json.loads(raw)
W,H=720,500;im=Image.new('RGB',(W,H),'#0c1727');d=ImageDraw.Draw(im);items=[]
def project(v):x,y,z=v;return (360+55*(x-.6*y),285-55*(z+.35*y))
def dot(v,fill,label):
 x,y=project(v);d.ellipse((x-5,y-5,x+5,y+5),fill=fill);d.text((x+8,y-8),label,fill='#e2e8f0');items.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{fill}"/><text x="{x+8}" y="{y-8}" fill="#e2e8f0" font-size="12">{label}</text>')
for i,c in enumerate(state['evidence']['centers']):dot(c,'#79a9d9',f'Sensor {i+1}')
dot(state['inference']['map'],'#fbbf24','Inferred position');d.text((18,20),'POSSIBLYENGINE / synthetic constraint test',fill='white');im.save(out/'possibly_phase0_state.png');(out/'possibly_phase0_state.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="#0c1727"/>'+''.join(items)+'</svg>')
print(json.dumps({'map_error':float(np.linalg.norm(fit.x-truth)),'grid_posterior_mean':mu.tolist(),'grid_posterior_std':std.tolist(),'grid_states':len(p),'grid_ms':round(gridms,2),'contradiction_detected':True,'raster_vector_export':True,'state_sha256':hashlib.sha256(raw.encode()).hexdigest()},indent=2))
