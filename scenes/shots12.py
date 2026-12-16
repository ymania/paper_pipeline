"""Offline pan/tilt shot lists using the v07 optical frame convention."""
from patrol12 import geometry,SITES,Path,np,json,sys
from robot07 import pose,transform,K

def shots(station,targets):
    slots=station['visible']
    if not slots:return []
    eye=np.r_[station['xy'],1.2]
    pts=np.array([targets[s] for s in slots])
    rays=pts-eye;rays/=np.linalg.norm(rays,axis=1)[:,None]
    options=[]
    for z in rays:
        x=np.cross(z,[0,0,1]);x/=np.linalg.norm(x)
        R=np.stack([x,np.cross(z,x),z])
        q=(pts-eye)@R.T
        uv=q[:,:2]*800/np.maximum(q[:,2:],1e-9)+[400,320]
        inside=(q[:,2]>0)&(uv[:,0]>=40)&(uv[:,0]<760)&(uv[:,1]>=40)&(uv[:,1]<600)
        options.append((R,uv,inside))
    remaining=np.ones(len(slots),bool);schedule=[]
    while remaining.any():
        R,uv,inside=max(options,key=lambda t:(remaining&t[2]).sum())
        if not (inside&remaining).any():raise ValueError('uncovered')
        row=dict(key=f'shot{len(schedule)}',image_ns=0,pose_ns=0,K=K,size=[800,640],
                 building_map=np.eye(4).tolist(),map_base=transform(np.eye(3),[*station['xy'],0]),
                 base_optical=transform(R.T,[0,0,1.2]))
        v=pose(row)
        if not np.allclose(v['C'],eye) or not np.allclose(v['R'],R):raise ValueError('pose')
        schedule.append(dict(simulated=True,yaw_deg=float(np.degrees(np.arctan2(R[2,1],R[2,0]))),
                             pitch_deg=float(np.degrees(np.arcsin(R[2,2]))),camera=row,
                             pixels={slots[j]:uv[j].round(3).tolist() for j in np.flatnonzero(inside&remaining)}))
        remaining&=~inside
    return schedule

if __name__=='__main__':
    out=Path(sys.argv[1])
    for name,layout in SITES.items():
        _,x,_,ids=geometry(layout)
        data=json.loads((out/(name+'.json')).read_text())
        schedule={}
        for method in ['fixed','active']:
            schedule[method]=[shots(s,dict(zip(ids,x))) for s in data[method]['stations']]
            print(name,method,sum(map(len,schedule[method])))
        (out/(name+'_shots.json')).write_text(json.dumps(schedule,indent=1))
