"""[BE/FE] Meaningful integrity and dashboard-view verification."""
import bootstrap
from bootstrap import ROOT
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from app import app, render_view, VIEWS, MAX_DURATION

def main():
    r=ROOT/'results'; split=pd.read_csv(r/'split.csv'); clean=pd.read_csv(r/'cleaned.csv')
    assert len(clean)>=50000
    assert split.groupby('track_id').partition.nunique().max()==1
    assert len(split)==len(clean) and split.row_id.nunique()==len(clean)
    train=clean.merge(split[split.used_for_training][['row_id']],on='row_id')
    for a,b in GroupKFold(3).split(train,groups=train.track_id):
        assert not set(train.iloc[a].track_id)&set(train.iloc[b].track_id)
    assert len(pd.read_csv(r/'embedding.csv'))==clean.track_id.nunique()
    for name in ['majority_baseline','knn','decision_tree','naive_bayes','lda']:
        cm=pd.read_csv(r/f'confusion_{name}.csv',index_col=0)
        assert int(cm.to_numpy().sum())==int(split.partition.eq('test').sum())
    assert abs(pd.read_csv(r/'pca_variance.csv').explained_variance.sum()-1)<1e-8
    checked=[]
    args=['energy','valence','track_genre',['classical','techno','rock','jazz'],[0,100],[0,MAX_DURATION],'all',[],1000,'KNN','kmeans']
    for tab,views in VIEWS.items():
        for view in views:
            fig,df,note,n=render_view(view,*args)
            assert fig is not None and note
            fig.to_json()
            checked.append({'tab':tab,'view':view,'rows':len(df)})
            print('PASS',view,flush=True)
    for view in VIEWS['explore']:
        fig,df,note,n=render_view(view,'tempo','tempo','explicit',['missing-genre'],[0,1],[0,.1],'all',[],500,'KNN','gmm')
        assert n==0 and 'No tracks' in note
    for feature in ['popularity','artist_count']:
        for method in ['kmeans','gmm']:
            fig,df,note,n=render_view('Cluster profiles',feature,'energy','explicit',[],[0,100],[0,MAX_DURATION],'all',[],500,'KNN',method)
            assert feature in df and len(df)>=2
    client=app.server.test_client()
    for path in ['/','/_dash-layout','/_dash-dependencies','/health']:
        assert client.get(path).status_code==200,path
    result={'integrity':'passed','empty_filters':'passed','http':'passed','views':checked}
    (r/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('All integrity checks and',len(checked),'dashboard views passed.')

if __name__=='__main__': main()
