"""Small supervised window pixel baseline; depth and normals are oracle inputs."""
import cv2,json,sys
import numpy as np
from pathlib import Path

def samples(folder,tag,training):
    scene=json.loads((folder/'scene.json').read_text())
    ids={q['id'] for q in scene['objects']}
    assert ids==set(range(1,len(ids)+1))
    assert all(a in ids and b in ids for a,k,b in scene['edges'])
    lut=np.array([0]+[scene['classes'].index(q['kind']) for q in scene['objects']])
    rng=np.random.default_rng(801)
    for v in scene['views']:
        key=v['key']
        with np.load(folder/(key+'.npz')) as z:
            d=z['depth'];n=z['normal'];inst=z['instance'];sem=z['semantic']
        assert np.array_equal(lut[inst],sem) and np.array_equal(d>0,inst>0)
        im=cv2.imread(str(folder/(key+'_'+tag+'.png')))
        y=sem==scene['classes'].index('window')
        X=np.dstack([im/127.5-1,d/60-1,n]).astype('f4')
        if training:
            idx=np.concatenate([rng.choice(np.flatnonzero(y==k),1200) for k in (0,1)])
            yield X.reshape(-1,7)[idx],y.ravel()[idx]
        else:yield X.reshape(-1,7),y.ravel()

def main(root):
    cv2.setNumThreads(1)
    data=list(samples(root/'dev','clutter',True))
    X,Y=[np.concatenate(v) for v in zip(*data)]
    metrics={}
    for size,aug in [(3,False),(7,False),(7,True)]:
        label=str(size)+('_aug' if aug else '')
        if aug:
            rng=np.random.default_rng(888)
            gains=rng.uniform(.5,1.1,(len(X),1))
            X[:,:3]=np.clip((X[:,:3]+1)*gains+rng.uniform(0,.14,(len(X),1))-1,-1,1)
        cv2.setRNGSeed(808)
        net=cv2.ml.ANN_MLP_create()
        net.setLayerSizes(np.array([size,12,1],'i4'))
        net.setActivationFunction(cv2.ml.ANN_MLP_SIGMOID_SYM,1,1)
        net.setTrainMethod(cv2.ml.ANN_MLP_RPROP)
        net.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER,50,0))
        if not net.train(X[:,:size].copy(),cv2.ml.ROW_SAMPLE,(Y.astype('f4')*2-1)[:,None]):raise RuntimeError()
        net.save(str(root/f'mlp{label}.xml'))
        for tag in ('clutter','dim'):
            tp=fp=fn=0
            for x,y in samples(root/'holdout',tag,False):
                pred=net.predict(x[:,:size].copy())[1].ravel()>0
                tp+=int((pred&y).sum());fp+=int((pred&~y).sum());fn+=int((~pred&y).sum())
            metrics[f'{label}_{tag}']=dict(tp=tp,fp=fp,fn=fn,iou=tp/(tp+fp+fn))
    print(metrics)
    (root/'segmentation.json').write_text(json.dumps(metrics,indent=2))

if __name__=='__main__':main(Path(sys.argv[1]))
