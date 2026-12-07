"""[BE] Reproducible Spotify analytics. Run: python analysis.py."""
import bootstrap
from bootstrap import ROOT
import os
os.environ.setdefault('OMP_NUM_THREADS', '4')
import json
import hashlib
import platform
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial.distance import pdist, squareform
from sklearn import __version__ as sklearn_version
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder, label_binarize
from sklearn.model_selection import GroupShuffleSplit, GroupKFold, cross_validate
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LinearRegression, Ridge, Lasso, ElasticNet
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture
from sklearn.metrics import (accuracy_score, precision_recall_fscore_support,
    classification_report, confusion_matrix, roc_curve, roc_auc_score,
    mean_squared_error, mean_absolute_error, r2_score, silhouette_score,
    adjusted_rand_score, normalized_mutual_info_score)
from threadpoolctl import threadpool_limits

SEED = 3654
OUT = ROOT / 'results'
AUDIO = ['duration_min', 'danceability', 'energy', 'loudness', 'speechiness',
         'acousticness', 'instrumentalness', 'liveness', 'valence', 'tempo']
CAT = ['explicit', 'key', 'mode', 'time_signature']
NUM = AUDIO + ['popularity', 'artist_count']

def save_table(name, frame, index=False):
    frame.to_csv(OUT / f'{name}.csv', index=index)

def save_json(name, value):
    (OUT / f'{name}.json').write_text(json.dumps(value, indent=2, default=lambda x: x.item() if hasattr(x, 'item') else str(x)), encoding='utf-8')

def preprocessor():
    return ColumnTransformer([
        ('num', Pipeline([('impute', SimpleImputer(strategy='median')), ('scale', StandardScaler())]), AUDIO),
        ('cat', Pipeline([('impute', SimpleImputer(strategy='constant', fill_value='unknown')),
                          ('encode', OneHotEncoder(handle_unknown='ignore', sparse_output=False))]), CAT)])

def clean():
    raw = pd.read_csv(ROOT / 'dataset.csv')
    log = {'raw_rows': len(raw), 'raw_columns': len(raw.columns), 'seed': SEED,
           'sha256': hashlib.sha256((ROOT / 'dataset.csv').read_bytes()).hexdigest(),
           'missing_before': raw.isna().sum().to_dict(), 'types_before': raw.dtypes.astype(str).to_dict()}
    df = raw.drop(columns=[c for c in raw if c.startswith('Unnamed')])
    for c in ['track_id', 'track_genre', 'artists', 'album_name', 'track_name']:
        df[c] = df[c].astype('string').str.strip().replace('', pd.NA)
    log['exact_duplicates_removed'] = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()
    valid = df.track_id.notna() & df.track_genre.notna()
    log['missing_identity_target_removed'] = int((~valid).sum())
    df = df.loc[valid].copy()
    log['range_errors_to_missing'] = {}
    limits = {c: (0, 1) for c in AUDIO if c not in ['duration_min', 'loudness', 'tempo']}
    limits.update(popularity=(0, 100), duration_ms=(0, np.inf), tempo=(0, np.inf),
                  key=(-1, 11), mode=(0, 1), time_signature=(0, 7))
    for c, (lo, hi) in limits.items():
        df[c] = pd.to_numeric(df[c], errors='coerce')
        bad = ~df[c].between(lo, hi) & df[c].notna()
        log['range_errors_to_missing'][c] = int(bad.sum())
        df.loc[bad, c] = np.nan
    log['zero_duration'] = int(df.duration_ms.eq(0).sum())
    log['zero_tempo'] = int(df.tempo.eq(0).sum())
    # Zero tempo can describe unpitched/ambient material; retain, do not invent a BPM.
    df['duration_min'] = df.duration_ms / 60000
    df['artist_count'] = df.artists.fillna('').map(lambda s: len(s.split(';')) if s else np.nan)
    for c in CAT:
        df[c] = df[c].map(lambda x: str(x).removesuffix('.0') if pd.notna(x) else 'unknown')
    df['key_label'] = df['key'].map(dict(zip(map(str, range(-1, 12)), ['Unknown','C','C#/Db','D','D#/Eb','E','F','F#/Gb','G','G#/Ab','A','A#/Bb','B']))).fillna('Unknown')
    df['mode_label'] = df['mode'].map({'0':'Minor','1':'Major'}).fillna('Unknown')
    df['popularity_tier'] = pd.cut(df.popularity, [-1, 33, 66, 100], labels=['Low (0–33)','Medium (34–66)','High (67–100)'])
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)
    df['row_id'] = np.arange(len(df))
    log.update(clean_rows=len(df), unique_tracks=int(df.track_id.nunique()), genres=int(df.track_genre.nunique()),
               multi_genre_tracks=int((df.groupby('track_id').track_genre.nunique() > 1).sum()),
               conflicting_audio_track_ids=int(df.groupby('track_id')[AUDIO].nunique().gt(1).any(axis=1).sum()),
               missing_after=df.isna().sum().to_dict())
    save_json('cleaning', log)
    save_table('cleaned', df)
    save_table('summary', df[NUM].describe().T.rename_axis('feature').reset_index())
    save_table('cleaned_head', df.head(10))
    save_table('correlation', df[NUM].corr(), True)
    save_table('covariance', df[NUM].cov(), True)
    for c in ['track_genre', *CAT, 'artists']:
        t = df[c].value_counts().rename_axis('category').reset_index(name='count')
        t['percentage'] = 100*t['count']/len(df)
        save_table('counts_'+c, t)
    save_table('genre_profiles', df.groupby('track_genre')[NUM].mean().reset_index())
    return df, log

def hypotheses(df):
    # A track may have several labels. Exclude cross-membership for independent groups.
    labels = df.groupby('track_id').track_genre.agg(set)
    def exclusive(genre, candidates):
        ids = labels[labels.map(lambda x: genre in x and len(x & set(candidates)) == 1)].index
        return df[df.track_id.isin(ids)].drop_duplicates('track_id').energy.dropna().to_numpy()
    pair = ['classical', 'techno']
    a, b = [exclusive(g, pair) for g in pair]
    t = stats.ttest_ind(a, b, equal_var=False)
    se = np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))
    dof = se**4 / ((a.var(ddof=1)/len(a))**2/(len(a)-1)+(b.var(ddof=1)/len(b))**2/(len(b)-1))
    ci = stats.t.interval(.95, dof, loc=a.mean()-b.mean(), scale=se)
    genres = ['classical', 'rock', 'techno']
    groups = [exclusive(g, genres) for g in genres]
    f = stats.f_oneway(*groups)
    # Explicit variance-ratio F test, in addition to the ANOVA F statistic.
    ratio = a.var(ddof=1)/b.var(ddof=1)
    pvar = min(1., 2*min(stats.f.cdf(ratio,len(a)-1,len(b)-1),stats.f.sf(ratio,len(a)-1,len(b)-1)))
    tests = [dict(test='Welch t-test', hypothesis='Equal mean energy: classical vs techno', statistic=t.statistic, p_value=t.pvalue,
                  n1=len(a), n2=len(b), effect=a.mean()-b.mean(), ci_low=ci[0], ci_high=ci[1]),
             dict(test='One-way ANOVA F-test', hypothesis='Equal mean energy: classical, rock, techno', statistic=f.statistic,p_value=f.pvalue),
             dict(test='Variance-ratio F-test',hypothesis='Equal energy variance: classical vs techno',statistic=ratio,p_value=pvar)]
    tests = pd.DataFrame(tests)
    tests['conclusion'] = np.where(tests.p_value < .05, 'Reject H0 at alpha=0.05', 'Do not reject H0 at alpha=0.05')
    save_table('hypotheses',tests)
    save_table('hypothesis_groups',pd.DataFrame([dict(genre=g,n=len(x),mean=x.mean(),std=x.std(ddof=1)) for g,x in zip(genres,groups)]))
    normal=[]
    unique=df.drop_duplicates('track_id')
    for c in ['tempo','loudness','duration_min','danceability']:
        x=unique[c].dropna().sample(n=min(5000,unique[c].notna().sum()),random_state=SEED)
        for name,fn in [('Shapiro–Wilk',stats.shapiro),('D’Agostino–Pearson',stats.normaltest)]:
            result=fn(x)
            normal.append(dict(feature=c,test=name,n=len(x),statistic=result.statistic,p_value=result.pvalue,critical_5pct=np.nan,reject=result.pvalue < .05))
        ad=stats.anderson(x,dist='norm')
        critical=ad.critical_values[list(ad.significance_level).index(5.)]
        normal.append(dict(feature=c,test='Anderson–Darling',n=len(x),statistic=ad.statistic,p_value=np.nan,critical_5pct=critical,reject=ad.statistic>critical))
    save_table('normality',pd.DataFrame(normal))

def supervised(df):
    dev_i,test_i=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=SEED).split(df,groups=df.track_id))
    dev,test=df.iloc[dev_i].copy(),df.iloc[test_i].copy()
    assert not set(dev.track_id)&set(test.track_id)
    assert set(dev.track_genre)==set(test.track_genre)
    # Fixed group sample bounds exact KNN and 3-fold CV costs; test is untouched.
    ids=np.random.default_rng(SEED).choice(dev.track_id.unique(),size=min(16000,dev.track_id.nunique()),replace=False)
    train=dev[dev.track_id.isin(ids)].copy()
    assert set(train.track_genre)==set(test.track_genre)
    save_table('split',pd.concat([dev[['row_id','track_id']].assign(partition='development'),test[['row_id','track_id']].assign(partition='test')]).assign(used_for_training=lambda t:t.track_id.isin(ids)))
    artists=lambda f:set(';'.join(f.artists.dropna()).split(';'))
    info=dict(development_rows=len(dev),training_rows=len(train),training_tracks=len(ids),test_rows=len(test),test_tracks=int(test.track_id.nunique()),
              shared_track_ids=0, shared_artists=len(artists(train)&artists(test)), folds=3,
              note='Group-random 80/20 split; reproducible 16,000-track development subset for all supervised comparisons. No tuning on test.')
    save_json('split_summary',info)
    models={'Majority baseline':DummyClassifier(strategy='most_frequent'),
            'KNN':KNeighborsClassifier(n_neighbors=15,n_jobs=4),
            'Decision tree':DecisionTreeClassifier(max_depth=18,min_samples_leaf=12,random_state=SEED),
            'Naive Bayes':GaussianNB(var_smoothing=1e-5),
            'LDA':LinearDiscriminantAnalysis(solver='lsqr',shrinkage='auto')}
    metrics=[]; cvrows=[]; rocs=[]; predictions=[]
    y=train.track_genre; yt=test.track_genre; classes=np.sort(df.track_genre.unique())
    bins=label_binarize(yt,classes=classes)
    tree=None
    for name, model in models.items():
        print('Classification:',name,flush=True)
        pipe=Pipeline([('preprocess',preprocessor()),('model',model)])
        cv=cross_validate(pipe,train,y,groups=train.track_id,cv=GroupKFold(3),scoring=['accuracy','f1_macro'],n_jobs=1)
        for i in range(3):
            cvrows.append(dict(model=name,fold=i+1,accuracy=cv['test_accuracy'][i],f1_macro=cv['test_f1_macro'][i]))
        pipe.fit(train,y)
        pred=pipe.predict(test); probs=pipe.predict_proba(test)
        assert np.array_equal(pipe.classes_,classes)
        p,r,f,_=precision_recall_fscore_support(yt,pred,average='macro',zero_division=0)
        auc=roc_auc_score(yt,probs,labels=classes,multi_class='ovr',average='macro')
        metrics.append(dict(model=name,accuracy=accuracy_score(yt,pred),precision_macro=p,recall_macro=r,f1_macro=f,auc_macro=auc,cv_accuracy_mean=cv['test_accuracy'].mean(),cv_accuracy_sd=cv['test_accuracy'].std(ddof=1)))
        slug=name.lower().replace(' ','_')
        save_table('confusion_'+slug,pd.DataFrame(confusion_matrix(yt,pred,labels=classes),index=classes,columns=classes),True)
        save_table('per_genre_'+slug,pd.DataFrame(classification_report(yt,pred,output_dict=True,zero_division=0)).T.rename_axis('genre').reset_index())
        for genre in ['micro',*classes]:
            truth,score=(bins.ravel(),probs.ravel()) if genre=='micro' else (bins[:,list(classes).index(genre)],probs[:,list(classes).index(genre)])
            fpr,tpr,_=roc_curve(truth,score)
            # Preserve at most 250 evenly spaced curve vertices for lightweight UI.
            keep=np.unique(np.linspace(0,len(fpr)-1,min(250,len(fpr))).astype(int))
            rocs.extend(dict(model=name,genre=genre,fpr=fpr[i],tpr=tpr[i]) for i in keep)
        predictions.append(pd.DataFrame({'row_id':test.row_id,'model':name,'actual':yt,'predicted':pred}))
        if name=='Decision tree':
            tree=pipe
            save_table('feature_importance',pd.DataFrame({'feature':pipe[0].get_feature_names_out(),'importance':model.feature_importances_}).sort_values('importance',ascending=False))
    save_table('classification_metrics',pd.DataFrame(metrics)); save_table('cv',pd.DataFrame(cvrows)); save_table('roc',pd.DataFrame(rocs))
    save_table('predictions',pd.concat(predictions))
    cols=['duration_min','tempo','loudness']; q1=train[cols].quantile(.25); q3=train[cols].quantile(.75)
    lower=q1-1.5*(q3-q1); upper=q3+1.5*(q3-q1)
    flagged=lambda f: ((f[cols]<lower)|(f[cols]>upper)).any(axis=1)
    save_table('outlier_fences',pd.DataFrame({'feature':cols,'lower':lower.values,'upper':upper.values}))
    keep=~flagged(train)
    reduced=Pipeline([('preprocess',preprocessor()),('model',DecisionTreeClassifier(max_depth=18,min_samples_leaf=12,random_state=SEED))]).fit(train.loc[keep],y.loc[keep])
    sensitivity=[]
    for name,pipe,n in [('All training records',tree,len(train)),('IQR-filtered training',reduced,int(keep.sum()))]:
        pred=pipe.predict(test)
        sensitivity.append(dict(variant=name,training_rows=n,accuracy=accuracy_score(yt,pred),f1_macro=precision_recall_fscore_support(yt,pred,average='macro',zero_division=0)[2]))
    save_table('outlier_sensitivity',pd.DataFrame(sensitivity))
    save_table('outlier_flags',df[['row_id','track_id']].assign(flagged=flagged(df)))
    # Supervised dimensionality reductions fitted on training only, no genre leakage.
    scale=Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())])
    x=scale.fit_transform(train[AUDIO]); xt=scale.transform(test[AUDIO])
    pca=PCA(n_components=.9,svd_solver='full').fit(x)
    lda=LinearDiscriminantAnalysis(n_components=2,solver='svd').fit(x,y)
    projections=test[['row_id','track_id','track_genre']].copy()
    projections[['PC1','PC2']]=pca.transform(xt)[:,:2]
    projections[['LD1','LD2']]=lda.transform(xt)
    save_table('supervised_projections',projections)
    variants=[]
    for name,xtr,xte in [('Original audio',x,xt),('PCA 90%',pca.transform(x),pca.transform(xt)),('LDA 2D',lda.transform(x),lda.transform(xt))]:
        m=DecisionTreeClassifier(max_depth=18,min_samples_leaf=12,random_state=SEED).fit(xtr,y)
        pred=m.predict(xte)
        variants.append(dict(features=name,dimensions=xtr.shape[1],accuracy=accuracy_score(yt,pred),f1_macro=precision_recall_fscore_support(yt,pred,average='macro',zero_division=0)[2]))
    save_table('reduction_comparison',pd.DataFrame(variants))
    # Popularity is a separate continuous outcome, never an audio genre predictor.
    regmetrics=[]; coeff=[]; regpred=[]
    tr=train[train.popularity.notna()]; te=test[test.popularity.notna()]
    for name,model in {'OLS':LinearRegression(),'Ridge L2':Ridge(alpha=10),'Lasso L1':Lasso(alpha=.1,max_iter=10000),'Elastic net':ElasticNet(alpha=.1,l1_ratio=.5,max_iter=10000)}.items():
        pipe=Pipeline([('preprocess',preprocessor()),('model',model)])
        cv=cross_validate(pipe,tr,tr.popularity,groups=tr.track_id,cv=GroupKFold(3),scoring='neg_root_mean_squared_error')
        pipe.fit(tr,tr.popularity); pred=pipe.predict(te)
        regmetrics.append(dict(model=name,rmse=np.sqrt(mean_squared_error(te.popularity,pred)),mae=mean_absolute_error(te.popularity,pred),r2=r2_score(te.popularity,pred),cv_rmse=-cv['test_score'].mean()))
        coeff.extend(dict(model=name,feature=c,coefficient=v) for c,v in zip(pipe[0].get_feature_names_out(),model.coef_))
        regpred.append(pd.DataFrame({'row_id':te.row_id,'model':name,'actual':te.popularity,'predicted':pred}))
    save_table('regression_metrics',pd.DataFrame(regmetrics)); save_table('coefficients',pd.DataFrame(coeff)); save_table('regression_predictions',pd.concat(regpred))
    vif=[]
    for j,c in enumerate(AUDIO):
        score=LinearRegression().fit(np.delete(x,j,axis=1),x[:,j]).score(np.delete(x,j,axis=1),x[:,j])
        vif.append(dict(feature=c,vif=1/(1-score)))
    save_table('vif',pd.DataFrame(vif))

def unsupervised(df):
    unique=df.drop_duplicates('track_id').copy()
    prep=Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())])
    x=prep.fit_transform(unique[AUDIO])
    pca=PCA().fit(x); pcs=pca.transform(x)
    save_table('pca_variance',pd.DataFrame({'component':np.arange(1,len(AUDIO)+1),'explained_variance':pca.explained_variance_ratio_,'cumulative_variance':np.cumsum(pca.explained_variance_ratio_),'singular_value':pca.singular_values_}))
    save_table('pca_loadings',pd.DataFrame(pca.components_.T,index=AUDIO,columns=[f'PC{i+1}' for i in range(len(AUDIO))]),True)
    condition=float(pca.singular_values_[0]/pca.singular_values_[-1])
    save_json('pca_summary',dict(condition_number=condition,components_90pct=int(np.searchsorted(np.cumsum(pca.explained_variance_ratio_),.9)+1),population='Unique tracks; exploratory fit on all tracks'))
    z=x[:30]
    distances=[]
    for metric in ['euclidean','cityblock','cosine']:
        matrix=squareform(pdist(z,metric=metric))
        for i in range(len(z)):
            for j in range(i+1,len(z)):
                distances.append(dict(track_a=unique.iloc[i].track_id,track_b=unique.iloc[j].track_id,metric=metric,distance=matrix[i,j]))
    save_table('distances',pd.DataFrame(distances))
    rng=np.random.default_rng(SEED); fit_idx=rng.choice(len(x),size=min(20000,len(x)),replace=False)
    evaluation_idx=rng.choice(len(x),size=min(1500,len(x)),replace=False)
    qualities=[]; fitted={}
    for k in range(2,11):
        print('Clustering k =',k,flush=True)
        km=KMeans(n_clusters=k,n_init=10,random_state=SEED).fit(x[fit_idx])
        gm=GaussianMixture(n_components=k,covariance_type='diag',n_init=2,reg_covar=1e-5,max_iter=200,random_state=SEED).fit(x[fit_idx])
        for method,m in [('K-means',km),('GMM (EM)',gm)]:
            labs=m.predict(x[evaluation_idx])
            qualities.append(dict(method=method,k=k,silhouette=silhouette_score(x[evaluation_idx],labs),inertia=km.inertia_ if method=='K-means' else np.nan,bic=gm.bic(x[fit_idx]) if method!='K-means' else np.nan,converged=bool(gm.converged_) if method!='K-means' else True))
            fitted[(method,k)]=m
    quality=pd.DataFrame(qualities); save_table('cluster_quality',quality)
    chosen={}
    for method,column,asc in [('K-means','silhouette',False),('GMM (EM)','bic',True)]:
        k=int(quality[quality.method==method].sort_values(column,ascending=asc).iloc[0].k)
        m=fitted[(method,k)]; labs=m.predict(x); slug='kmeans' if method=='K-means' else 'gmm'
        unique[slug]=labs
        save_table('cluster_profiles_'+slug,unique.groupby(slug)[AUDIO].mean().reset_index().rename(columns={slug:'cluster'}))
        # Each unique song distributes weight equally over all its genre labels.
        memberships=df[['track_id','track_genre']].drop_duplicates().merge(unique[['track_id',slug]],on='track_id')
        memberships['weight']=1/memberships.groupby('track_id').track_id.transform('size')
        mix=memberships.pivot_table(index=slug,columns='track_genre',values='weight',aggfunc='sum',fill_value=0)
        mix=mix.div(mix.sum(axis=1),axis=0)
        save_table('cluster_genres_'+slug,mix,True)
        chosen[method]=dict(k=k,selection='maximum sampled silhouette' if slug=='kmeans' else 'minimum training BIC',ari_first_label=adjusted_rand_score(unique.track_genre,labs),nmi_first_label=normalized_mutual_info_score(unique.track_genre,labs))
    unique['PC1']=pcs[:,0]; unique['PC2']=pcs[:,1]
    sample=unique.sample(n=min(4000,len(unique)),random_state=SEED)
    save_table('embedding',unique[['track_id','PC1','PC2','kmeans','gmm']]); save_table('plot_sample',sample)
    save_table('sample_comparison',pd.DataFrame({'full_mean':unique[AUDIO].mean(),'sample_mean':sample[AUDIO].mean(),'absolute_difference':abs(unique[AUDIO].mean()-sample[AUDIO].mean())}).rename_axis('feature').reset_index())
    save_json('clustering_summary',dict(chosen=chosen,unique_tracks=len(unique),fit_sample=len(fit_idx),silhouette_sample=len(evaluation_idx),plot_sample=len(sample),note='GMM uses diagonal covariance and EM; model selection is exploratory. ARI/NMI use a seeded first label only and are limited by multilabel ambiguity.'))

def main():
    OUT.mkdir(exist_ok=True)
    with threadpool_limits(limits=4):
        df,log=clean()
        print('Cleaned:',log['clean_rows'],'rows;',log['unique_tracks'],'unique tracks',flush=True)
        hypotheses(df)
        supervised(df)
        unsupervised(df)
    save_json('environment',dict(python=platform.python_version(),pandas=pd.__version__,numpy=np.__version__,sklearn=sklearn_version,seed=SEED))
    print('Analysis complete:',OUT,flush=True)

if __name__=='__main__':
    main()
