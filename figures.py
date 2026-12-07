"""[FE] All report figures are generated in Python; each has an observation."""
import bootstrap
from bootstrap import ROOT
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter
import seaborn as sns
from scipy import stats
from analysis import AUDIO, NUM, SEED

R=ROOT/'results'; F=ROOT/'deliverables'/'figures'
CATALOG=[]
def read(name): return pd.read_csv(R/f'{name}.csv')
def finish(name,title,observation,fig=None):
    fig=fig or plt.gcf()
    for ax in fig.axes:
        ax.grid(True,alpha=.18)
        def numeric_labels(labels):
            try:
                for label in labels:
                    if label.get_text(): float(label.get_text().replace('−','-'))
                return True
            except ValueError: return False
        if ax.get_xscale()=='linear' and numeric_labels(ax.get_xticklabels()): ax.xaxis.set_major_formatter(FormatStrFormatter('%.2f'))
        if ax.get_yscale()=='linear' and numeric_labels(ax.get_yticklabels()): ax.yaxis.set_major_formatter(FormatStrFormatter('%.2f'))
        if hasattr(ax,'zaxis'): ax.zaxis.set_major_formatter(FormatStrFormatter('%.2f'))
    fig.tight_layout()
    path=F/f'{name}.png'; fig.savefig(path,dpi=140,bbox_inches='tight'); plt.close(fig)
    CATALOG.append(dict(file=path.name,title=title,observation=observation,owner='FE'))

def main():
    F.mkdir(parents=True,exist_ok=True)
    sns.set_theme(style='whitegrid',palette='colorblind',font_scale=.95)
    plt.rcParams.update({'figure.figsize':(10,5),'axes.titlesize':15,'axes.labelsize':11})
    df=read('cleaned'); sample=read('plot_sample'); profiles=read('genre_profiles')
    selected=['classical','techno','rock','jazz']; sub=df[df.track_genre.isin(selected)]
    fig,axes=plt.subplots(2,2,figsize=(12,8))
    for c,ax in zip(['tempo','duration_min','popularity','danceability'],axes.ravel()):
        for g in ['classical','techno']:
            sns.kdeplot(data=sub[sub.track_genre==g],x=c,ax=ax,label=g,warn_singular=False)
        ax.set(title=c.replace('_',' ').title()+' distribution',xlabel=c,ylabel='Density'); ax.legend()
    finish('01_distribution_story','Four views of contrasting genres',f"Classical mean energy is {sub[sub.track_genre=='classical'].energy.mean():.2f}; techno is {sub[sub.track_genre=='techno'].energy.mean():.2f}. Differences depend on the feature, and distributions overlap.",fig)
    fig,ax=plt.subplots(); sns.histplot(df.tempo,bins=45,kde=True,ax=ax); ax.set(title='Tempo distribution with KDE',xlabel='Tempo (BPM)',ylabel='Track records')
    finish('02_histogram','Tempo histogram and KDE',f"Mean tempo is {df.tempo.mean():.2f} BPM; median is {df.tempo.median():.2f} BPM. Multiple peaks are inconsistent with a single simple normal model.")
    counts=df.track_genre.value_counts().sort_values(ascending=False).head(12).sort_values()
    fig,ax=plt.subplots(); bars=ax.barh(counts.index,counts.values); ax.bar_label(bars,padding=2); ax.set(title='Most represented genre labels after cleaning',xlabel='Track records',ylabel='Genre'); ax.set_xlim(0,counts.max()*1.15)
    finish('03_count','Sorted genre count plot',f"The largest genre has {df.track_genre.value_counts().max():,} records. Near-equal genre sizes reflect dataset construction, not real-world listening shares.")
    tab=pd.crosstab(sub.track_genre,sub.explicit).reindex(selected)
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    for ax,stacked in zip(axes,[False,True]):
        tab.plot.bar(stacked=stacked,ax=ax,rot=15)
        for cont in ax.containers: ax.bar_label(cont,label_type='center' if stacked else 'edge',fontsize=8)
        ax.set(title='Explicit content: '+('stacked' if stacked else 'grouped'),xlabel='Genre',ylabel='Track records'); ax.legend(title='Explicit')
    finish('04_grouped_stacked','Grouped and stacked categorical bars','Explicit-content prevalence varies across these genres; counts describe supplied records rather than exposure or listener preferences.',fig)
    fig,ax=plt.subplots(); counts=df.explicit.value_counts(); ax.pie(counts,labels=counts.index.astype(str),autopct='%.2f%%',startangle=90); ax.set(title='Explicit-content composition',xlabel='Explicit status',ylabel='Share of records'); ax.legend(counts.index.astype(str),title='Explicit',loc='upper right')
    finish('05_pie','Explicit-content pie chart',f"Explicit records comprise {100*df.explicit.astype(str).str.lower().eq('true').mean():.2f}% of the cleaned rows.")
    grid=sns.pairplot(sub.sample(n=min(900,len(sub)),random_state=SEED),vars=['energy','valence','acousticness'],hue='track_genre',diag_kind='hist',plot_kws={'alpha':.35,'s':12}); grid.fig.suptitle('Audio feature relationships by genre',y=1.02)
    finish('06_pair','Audio-feature pair plot','Energy and acousticness tend to move in opposite directions. Genre clouds overlap, limiting separation with any single pair.',grid.fig)
    fig,ax=plt.subplots(figsize=(11,9)); corr=df[NUM].corr(); sns.heatmap(corr,annot=True,fmt='.2f',cmap='vlag',center=0,ax=ax,cbar_kws={'label':'Pearson correlation'}); ax.set(title='Pearson correlation of numerical features',xlabel='Feature',ylabel='Feature')
    finish('07_correlation','Correlation heatmap',f"Energy–loudness correlation is {corr.loc['energy','loudness']:.2f}. Related predictors motivate the VIF and regularization checks.")
    fig,axes=plt.subplots(2,2,figsize=(11,8))
    for c,ax in zip(['tempo','loudness','duration_min','danceability'],axes.ravel()):
        stats.probplot(sample[c].dropna(),dist='norm',plot=ax); ax.set(title=c+' normal Q–Q',xlabel='Theoretical normal quantile',ylabel='Observed value'); ax.legend(['Observed','Reference'])
    finish('08_qq','Normality Q–Q plots','Tail departures and curvature show that approximate normality is feature-dependent; formal tests are sensitive at this sample size.',fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5)); sns.boxplot(data=sub,x='track_genre',y='energy',hue='track_genre',legend=False,ax=axes[0]); sns.violinplot(data=sub,x='track_genre',y='energy',hue='track_genre',legend=False,ax=axes[1],cut=0)
    for ax,t in zip(axes,['Energy box plots','Energy violin plots']): ax.set(title=t,xlabel='Genre',ylabel='Energy')
    finish('09_box_violin','Box and violin comparisons','The violin plot reveals distribution shape beyond the median and quartiles. Classical tracks generally have lower energy than techno.',fig)
    bins=pd.cut(df.popularity,np.arange(-1,101,10)); area=pd.crosstab(bins,df.explicit)
    fig,ax=plt.subplots(); ax.stackplot(np.arange(len(area)),*[area[c] for c in area],labels=area.columns.astype(str)); ax.set(title='Record composition across popularity bands',xlabel='Popularity band (10-point steps)',ylabel='Track records'); ax.legend(title='Explicit')
    finish('10_area','Popularity composition area plot','This area chart orders popularity bins, not dates. No temporal trend is implied by the connected bands.')
    grid=sns.jointplot(data=sample,x='energy',y='valence',kind='scatter',alpha=.25,s=8); grid.fig.suptitle('Energy and valence: scatter with marginal histograms',y=1.02)
    finish('11_joint_scatter','Joint scatter plot','High-energy tracks span a wide valence range, so energetic music is not uniformly positive in mood.',grid.fig)
    grid=sns.jointplot(data=sample.sample(1000,random_state=SEED),x='energy',y='valence',kind='kde',fill=True); grid.fig.suptitle('Energy and valence joint density',y=1.02)
    finish('12_joint_kde','Joint KDE and contour plot','Density contours emphasize the crowded center and reduce the visual influence of isolated points.',grid.fig)
    fig=plt.figure(figsize=(10,7)); ax=fig.add_subplot(projection='3d'); cloud=ax.scatter(sample.energy,sample.valence,sample.acousticness,c=sample.popularity,cmap='viridis',s=4,alpha=.4); ax.set(title='Three dimensions of audio character',xlabel='Energy',ylabel='Valence',zlabel='Acousticness'); fig.colorbar(cloud,ax=ax,label='Popularity',shrink=.6)
    finish('13_3d','Three-dimensional audio scatter','The three-dimensional view shows continuous variation and overlap rather than sharply isolated genre islands.',fig)
    fig,ax=plt.subplots(); sns.kdeplot(data=sample,x='energy',y='acousticness',levels=10,ax=ax,cmap='viridis'); ax.set(title='Energy–acousticness density contours',xlabel='Energy',ylabel='Acousticness')
    finish('14_contour','Audio density contour','Higher acousticness is concentrated toward lower energy, with substantial spread around the relationship.')
    pca=read('pca_variance'); fig,axes=plt.subplots(1,2,figsize=(12,5)); axes[0].plot(pca.component,pca.explained_variance,'o-',label='Individual'); axes[1].plot(pca.component,pca.cumulative_variance,'o-',label='Cumulative'); axes[1].axhline(.9,ls='--',color='gray',label='90% target')
    for ax,t in zip(axes,['PCA scree','Cumulative explained variance']): ax.set(title=t,xlabel='Component',ylabel='Variance proportion'); ax.legend()
    finish('15_pca','PCA scree and cumulative variance',f"The first two PCs explain {pca.cumulative_variance.iloc[1]*100:.2f}% of standardized audio variance; the scatter is an incomplete projection.",fig)
    quality=read('cluster_quality'); fig,axes=plt.subplots(1,3,figsize=(15,4)); km=quality[quality.method=='K-means']; gm=quality[quality.method=='GMM (EM)']; axes[0].plot(km.k,km.inertia,'o-',label='K-means'); axes[1].plot(gm.k,gm.bic,'o-',label='GMM');
    for method,g in quality.groupby('method'): axes[2].plot(g.k,g.silhouette,'o-',label=method)
    for ax,t,y in zip(axes,['K-means elbow','GMM model selection','Sampled separation'],['Inertia','BIC (lower is better)','Silhouette']): ax.set(title=t,xlabel='Number of clusters',ylabel=y); ax.legend()
    finish('16_cluster_selection','K-means and GMM selection','K-means is selected by sampled silhouette, checked against the elbow; GMM uses minimum BIC. The criteria answer different questions.',fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    for ax,c in zip(axes,['kmeans','gmm']): sns.scatterplot(data=sample,x='PC1',y='PC2',hue=c,palette='tab10',s=10,alpha=.45,ax=ax); ax.set(title=c+' clusters on PCA',xlabel='Principal component 1',ylabel='Principal component 2'); ax.legend(title='Cluster',fontsize=8)
    finish('17_clusters','Cluster scatter projections','Clusters organize continuous audio profiles. Their overlap in two PCs does not alone determine separation in the full feature space.',fig)
    metrics=read('classification_metrics'); fig,ax=plt.subplots(); metrics.set_index('model')[['accuracy','f1_macro','auc_macro']].plot.bar(ax=ax,rot=15); ax.set(title='Held-out genre classification',xlabel='Model',ylabel='Score'); ax.legend(title='Metric')
    best=metrics.loc[metrics.f1_macro.idxmax()]
    finish('18_classifiers','Classifier comparison',f"{best.model} has the highest held-out macro F1 among these fixed candidates ({best.f1_macro:.2f}); this is a descriptive comparison, not test-set tuning.")
    roc=read('roc'); fig,ax=plt.subplots()
    for model,g in roc[roc.genre=='micro'].groupby('model'): ax.plot(g.fpr,g.tpr,label=model)
    ax.plot([0,1],[0,1],'--',color='gray',label='Chance'); ax.set(title='Micro-averaged one-vs-rest ROC',xlabel='False positive rate',ylabel='True positive rate'); ax.legend()
    finish('19_roc','Multiclass ROC curves','Micro ROC pools all one-vs-rest decisions. With 114 classes, many negatives can make ROC look stronger than exact-label accuracy; both metrics are reported.')
    slug='decision_tree'; cm=pd.read_csv(R/f'confusion_{slug}.csv',index_col=0); names=selected+['pop','hip-hop','country','ambient']; fig,ax=plt.subplots(figsize=(9,7)); sns.heatmap(cm.loc[names,names],annot=True,fmt='d',cmap='Blues',ax=ax,cbar_kws={'label':'Records'}); ax.set(title='Decision tree confusion: selected genres',xlabel='Predicted genre',ylabel='Actual genre')
    finish('20_confusion','Selected-genre confusion matrix','This readable subset omits predictions to other genres; complete 114 × 114 matrices are exported and accessible in the dashboard.')
    rp=read('regression_predictions'); rm=read('regression_metrics'); fig,axes=plt.subplots(1,2,figsize=(12,5)); s=rp[rp.model=='Ridge L2'].sample(n=min(2000,len(rp[rp.model=='Ridge L2'])),random_state=SEED); axes[0].scatter(s.actual,s.predicted,s=7,alpha=.2,label='Held-out tracks'); axes[0].plot([0,100],[0,100],'--',label='Perfect prediction'); axes[0].set(title='Ridge popularity fit',xlabel='Actual popularity',ylabel='Predicted popularity'); axes[0].legend(); axes[1].scatter(s.predicted,s.actual-s.predicted,s=7,alpha=.2); axes[1].axhline(0,color='gray',ls='--'); axes[1].set(title='Ridge residuals',xlabel='Predicted popularity',ylabel='Actual minus predicted')
    finish('21_regression','Regression fit and residuals',f"Ridge held-out R² is {rm[rm.model=='Ridge L2'].r2.iloc[0]:.2f}. Audio descriptors alone leave much of popularity unexplained.",fig)
    vif=read('vif').sort_values('vif'); fig,ax=plt.subplots(); bars=ax.barh(vif.feature,vif.vif); ax.bar_label(bars,fmt='%.2f',padding=2); ax.set(title='Multicollinearity of audio predictors',xlabel='Variance inflation factor',ylabel='Feature'); ax.set_xlim(0,vif.vif.max()*1.2)
    finish('22_vif','Variance inflation factors',f"The largest VIF is {vif.vif.max():.2f} for {vif.iloc[-1].feature}. VIF is computed on continuous predictors, avoiding the full-dummy intercept trap.")
    fig,ax=plt.subplots(); sns.boxplot(data=df[['duration_min','tempo','loudness']].melt(),x='variable',y='value',ax=ax); ax.set(title='Outlier review in original units',xlabel='Feature (different units)',ylabel='Observed value')
    finish('23_outliers','Outlier box plots','Duration, tempo, and loudness have different scales. IQR flags trigger sensitivity analysis; plausible extremes remain in the descriptive data.')
    cv=read('cv'); fig,ax=plt.subplots(); sns.lineplot(data=cv,x='fold',y='accuracy',hue='model',marker='o',ax=ax); ax.set(title='Group-aware cross-validation',xlabel='Development fold',ylabel='Accuracy'); ax.legend(title='Model')
    finish('24_cv','Cross-validation line plot','Every CV fold keeps each track ID together. Artist overlap remains possible, so scores do not measure performance on completely unseen artists.')
    projections=read('supervised_projections'); ps=projections[projections.track_genre.isin(selected)].sample(frac=1,random_state=SEED).head(2000); fig,axes=plt.subplots(1,2,figsize=(12,5))
    for ax,cols,title in [(axes[0],['PC1','PC2'],'Training-fitted PCA'),(axes[1],['LD1','LD2'],'Training-fitted LDA')]: sns.scatterplot(data=ps,x=cols[0],y=cols[1],hue='track_genre',s=12,alpha=.4,ax=ax); ax.set(title=title,xlabel=cols[0],ylabel=cols[1]); ax.legend(title='Genre',fontsize=8)
    finish('25_lda','Held-out PCA and LDA projections','LDA uses training genre labels whereas PCA uses variance alone. These plots show held-out tracks, with only four genres displayed for readability.',fig)
    (F/'catalog.json').write_text(json.dumps(CATALOG,indent=2),encoding='utf-8')
    print(f'Created {len(CATALOG)} figures with observations.',flush=True)

if __name__=='__main__': main()
