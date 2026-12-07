"""[FE] Interactive Dash + Bootstrap dashboard; consumes offline [BE] results."""
import bootstrap
from bootstrap import ROOT
import os
import json
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy import stats
from dash import Dash, Input, Output, State, dcc, html, dash_table
import dash_bootstrap_components as dbc
import plotly.express as px
import plotly.graph_objects as go
px.defaults.color_discrete_sequence=['#117a58','#e2a341','#3978a8','#9b567e','#79743e']

RESULTS=ROOT/'results'
SEED=3654
AUDIO=['duration_min','danceability','energy','loudness','speechiness','acousticness','instrumentalness','liveness','valence','tempo']
NUM=AUDIO+['popularity','artist_count']
@lru_cache(maxsize=64)
def table(name): return pd.read_csv(RESULTS/f'{name}.csv')
def metadata(name): return json.loads((RESULTS/f'{name}.json').read_text(encoding='utf-8'))
DATA=table('cleaned')
MODELS=table('classification_metrics').model.tolist()
GENRES=sorted(DATA.track_genre.unique())
MAX_DURATION=float(np.ceil(DATA.duration_min.max()))
VIEWS={
    'explore':['Distribution','Genre comparison','Audio scatter','Category counts','Explicit by genre','Three-dimensional audio'],
    'data':['Cleaning audit','Cleaned records','Descriptive statistics','Split and bias','Sample comparison'],
    'statistics':['Correlation','Covariance','Distances','Temporal applicability'],
    'inference':['Hypothesis tests','Group means','Normality tests','Q–Q plot'],
    'regression':['Regression scores','Coefficients','Prediction fit','VIF'],
    'classification':['Model scores','Cross-validation','ROC curve','Confusion matrix','Feature importance'],
    'structure':['PCA variance','Singular values','PCA loadings','PCA projection','LDA projection','Reduction comparison','Outlier flags','Outlier sensitivity'],
    'clusters':['Cluster selection','Cluster projection','Cluster profiles','Genre composition']}
LABELS={'explore':'Explore','data':'Data & bias','statistics':'Statistics','inference':'Inference','regression':'Regression','classification':'Classification','structure':'PCA & outliers','clusters':'Clusters'}
app=Dash(__name__,external_stylesheets=[dbc.themes.BOOTSTRAP],title='Spotify Track Analytics')
server=app.server

def options(items): return [{'label':str(s).replace('_',' ').title(),'value':s} for s in items]
def field(label,component): return html.Div([html.Label(label,className='control-label'),component],className='control-field')
app.layout=dbc.Container([
    dbc.Navbar(dbc.Container([html.Span([html.Img(src='/assets/mark.svg',height=18,alt='Data file',style={'marginRight':'8px'}),'CS/STAT 3654: Term Project']),dbc.DropdownMenu([dbc.DropdownMenuItem('Dataset source',href='https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset',target='_blank'),dbc.DropdownMenuItem('Random seed: 3654',disabled=True)],label='Project information',color='secondary')],fluid=True),color='light',className='topbar'),
    html.Header([html.H1('Spotify Track Analytics'),html.P(f'{len(DATA):,} cleaned records · {DATA.track_id.nunique():,} unique tracks · {len(GENRES)} genres'),html.H6('Bradley Fisher [BE] and Srinathan Raghunathan [FE]')],className='page-header'),
    dbc.Row([
        dbc.Col(dbc.Card([dbc.CardHeader(html.H4('Filters')),dbc.CardBody([
            field('Genres',dcc.Dropdown(id='genres',options=options(GENRES),value=['classical','techno','rock','jazz'],multi=True,placeholder='All genres')),
            field('Numerical feature',dbc.Select(id='feature',options=options(NUM),value='energy')),
            field('Compare with',dbc.Select(id='feature-y',options=options(NUM),value='valence')),
            field('Categorical feature',dbc.Select(id='category',options=options(['track_genre','explicit','key_label','mode_label','time_signature','popularity_tier']),value='track_genre')),
            field('Popularity range',dcc.RangeSlider(id='popularity',min=0,max=100,step=1,value=[0,100],marks={0:'0',50:'50',100:'100'},tooltip={'placement':'bottom','always_visible':False})),
            field('Duration range (minutes)',dcc.RangeSlider(id='duration',min=0,max=MAX_DURATION,step=.1,value=[0,MAX_DURATION],marks={0:'0',round(MAX_DURATION/2):f'{MAX_DURATION/2:.0f}',MAX_DURATION:f'{MAX_DURATION:.0f}'},tooltip={'placement':'bottom'})),
            field('Explicit content',dbc.RadioItems(id='explicit',options=options(['all','clean','explicit']),value='all',inline=True)),
            field('Display',dbc.Checklist(id='display',options=[{'label':'Normalize counts','value':'normalize'}],value=[],switch=True)),
            field('Scatter sample size',dcc.Slider(id='sample-size',min=500,max=4000,step=500,value=2000,marks={500:'500',2000:'2k',4000:'4k'})),
            dbc.Button('Reset filters',id='reset',outline=True,color='dark',className='w-100'),
            dbc.Tooltip('Filters update descriptive views. Evaluation views use fixed held-out results.',target='reset'),
            html.P('Empty genre selection includes all genres. Model metrics remain fixed; use the analysis controls to inspect them.',className='small-note mt-3')])],className='filters'),lg=3),
        dbc.Col([
            html.H2('Analysis',style={'fontSize':'20px'}),
            dbc.Tabs([dbc.Tab(label=label,tab_id=key) for key,label in LABELS.items()],id='tabs',active_tab='explore'),
            dbc.Card([dbc.CardBody([
                dbc.Row([dbc.Col(field('Analysis view',dbc.Select(id='view',options=options(VIEWS['explore']),value='Distribution')),md=4),dbc.Col(field('Classifier',dbc.Select(id='model',options=options(MODELS),value='KNN')),md=4),dbc.Col(field('Clustering method',dbc.Select(id='cluster-method',options=options(['kmeans','gmm']),value='kmeans')),md=4)]),
                html.Div([html.H3(id='view-title'),dbc.Badge(id='record-count',color='success',className='count-badge')],className='view-heading'),
                html.P(id='observation',className='observation'),
                dbc.Spinner(dcc.Graph(id='main-graph',config={'displaylogo':False,'toImageButtonOptions':{'format':'png','filename':'spotify-analysis'}},style={'height':'510px'}),color='primary'),
                html.Div([html.H5('Results'),dbc.Button('Download CSV',id='download-button',size='sm',outline=True,color='dark')],className='table-heading'),
                html.P('Displayed values use two decimal places. Downloads retain calculation precision.',className='small-note'),
                html.Div(id='result-table'),dcc.Store(id='download-data'),dcc.Download(id='download')
            ])],className='main-card')
        ],lg=9)
    ],className='workspace g-4'),
    html.Footer('Bradley Fisher [BE] · Srinathan Raghunathan [FE]  |  Spotify Tracks Dataset · Seed 3654 · Associations, not causal effects.')
],fluid=True,className='page-shell')

@app.callback(Output('view','options'),Output('view','value'),Input('tabs','active_tab'))
def change_tab(tab): return options(VIEWS[tab]),VIEWS[tab][0]

@app.callback(Output('genres','value'),Output('popularity','value'),Output('duration','value'),Output('explicit','value'),Output('display','value'),Input('reset','n_clicks'),prevent_initial_call=True)
def reset(_): return ['classical','techno','rock','jazz'],[0,100],[0,MAX_DURATION],'all',[]

def filter_data(genres,popularity,duration,explicit):
    f=DATA
    if genres: f=f[f.track_genre.isin(genres)]
    f=f[f.popularity.between(*popularity)&f.duration_min.between(*duration)]
    truth=f.explicit.astype(str).str.lower().eq('true')
    if explicit=='clean': f=f[~truth]
    elif explicit=='explicit': f=f[truth]
    return f

def empty_figure(message):
    fig=go.Figure(); fig.add_annotation(text=message,x=.5,y=.5,xref='paper',yref='paper',showarrow=False)
    fig.update_layout(xaxis_title='Selected view',yaxis_title='Value')
    return fig

def render_view(view,feature,feature_y,category,genres,popularity,duration,explicit,display,sample_size,model,cluster_method):
    f=filter_data(genres,popularity,duration,explicit)
    normalized='normalize' in display
    sample=f.sample(n=min(int(sample_size),len(f)),random_state=SEED)
    note='Descriptive records respond to the sidebar filters.'
    out=pd.DataFrame()
    fig=None
    descriptive=view in VIEWS['explore']+['Cleaned records','Descriptive statistics','Correlation','Covariance','Q–Q plot','Outlier flags']
    if descriptive and len(f)==0: return empty_figure('No tracks match these filters.'),pd.DataFrame(), 'No tracks match these filters. Widen the ranges or reset filters.',0
    if view=='Distribution':
        fig=px.histogram(f,x=feature,color='track_genre',nbins=40,barmode='overlay',histnorm='probability density' if normalized else None,opacity=.6)
        out=f.groupby('track_genre')[feature].describe().reset_index(); note=f'{feature}: filtered mean {f[feature].mean():.2f}, median {f[feature].median():.2f}. Genre distributions can overlap.'
    elif view=='Genre comparison':
        fig=px.box(f,x='track_genre',y=feature,color='track_genre',points=False); out=f.groupby('track_genre')[feature].describe().reset_index()
    elif view=='Audio scatter':
        fig=px.scatter(sample,x=feature,y=feature_y,color='track_genre',hover_name='track_name',opacity=.5); out=sample[['track_name','track_genre',feature]+([feature_y] if feature_y!=feature else [])]; note=f'Seeded sample of {len(sample):,} filtered records. Patterns are associations, not causal effects.'
    elif view=='Three-dimensional audio':
        fig=px.scatter_3d(sample,x=feature,y=feature_y,z='acousticness',color='track_genre',opacity=.5); out=sample[['track_name','track_genre',*dict.fromkeys([feature,feature_y,'acousticness'])]]
    elif view=='Category counts':
        out=f[category].astype(str).value_counts().rename_axis('category').reset_index(name='count'); out['percentage']=100*out['count']/len(f)
        fig=px.bar(out.head(30),x='category',y='percentage' if normalized else 'count',text_auto='.2f'); note='Sorted counts show the most frequent categories. The chart displays at most 30; the table includes all.'
    elif view=='Explicit by genre':
        out=f.groupby(['track_genre','explicit']).size().reset_index(name='count'); out['percentage']=100*out['count']/out.groupby('track_genre')['count'].transform('sum'); fig=px.bar(out,x='track_genre',y='percentage' if normalized else 'count',color='explicit',barmode='stack' if normalized else 'group',text_auto='.2f')
    elif view=='Cleaning audit':
        clean=metadata('cleaning'); out=pd.DataFrame({'stage':['Raw','Exact duplicates removed','Missing ID/target removed','Retained'],'records':[clean['raw_rows'],clean['exact_duplicates_removed'],clean['missing_identity_target_removed'],clean['clean_rows']]}); fig=px.bar(out,x='stage',y='records',text_auto=True); note='Drop exported index and exact duplicates; preserve overlapping genres. Range errors become missing; supervised imputers fit on training data only.'
    elif view=='Cleaned records':
        out=f[['track_name','artists','track_genre',*NUM]].head(5000); fig=px.histogram(f,x=feature,nbins=35); note='Cleaned record preview and matching distribution. Table/export capped at 5,000 rows; the complete clean CSV is in the project results folder.'
    elif view=='Descriptive statistics':
        out=f[NUM].describe().T.rename_axis('feature').reset_index(); fig=px.bar(out,x='feature',y='mean',error_y='std'); note='Mean and standard deviation are shown in original feature units; heights across differently scaled features are not directly comparable.'
    elif view=='Split and bias':
        s=metadata('split_summary'); out=pd.DataFrame({'partition':['Development','Training subset','Held-out test'],'records':[s['development_rows'],s['training_rows'],s['test_rows']]}); fig=px.bar(out,x='partition',y='records',text_auto=True); note=f"Seeded group split has zero shared track IDs. {s['shared_artists']:,} artist names overlap between training and test. Genre balance, catalog coverage, and ambiguous labels limit generalization."
    elif view=='Sample comparison':
        out=table('sample_comparison'); fig=px.bar(out,x='feature',y=['full_mean','sample_mean'],barmode='group'); note='Unique-track population compared with the seeded 4,000-track plotting sample. Sampling variability remains.'
    elif view in ['Correlation','Covariance']:
        matrix=f[NUM].corr() if view=='Correlation' else f[NUM].cov(); out=matrix.rename_axis('feature').reset_index(); fig=px.imshow(matrix,color_continuous_scale='RdBu_r',color_continuous_midpoint=0,text_auto='.2f',labels={'x':'Feature','y':'Feature','color':view}); note='Pearson measures linear association; covariance depends on units. Both reflect the filtered rows and may weight cross-genre repeats.'
    elif view=='Distances':
        out=table('distances'); fig=px.box(out,x='metric',y='distance',color='metric'); note='Euclidean, Manhattan (cityblock), and cosine distances for 30 seeded unique tracks, computed on standardized audio features. Distance scales are not interchangeable.'
    elif view=='Temporal applicability':
        out=pd.DataFrame({'decision':['Not applicable'],'reason':['No timestamps or chronological series; row order is not time.']}); fig=empty_figure('No valid time axis: ACF is not applicable.'); note='The dataset is a track snapshot. An ACF of arbitrary CSV row order would be misleading, so no time series is invented.'
    elif view=='Hypothesis tests':
        out=table('hypotheses'); fig=px.bar(out,x='test',y='statistic',color='test'); note='Welch t: classical vs techno mean energy. ANOVA F: classical/rock/techno means. Variance F: classical vs techno variance. Alpha 0.05; cross-membership excluded. F tests are sensitive to nonnormality; small p-values are not causal evidence.'
    elif view=='Group means':
        out=table('hypothesis_groups'); fig=px.bar(out,x='genre',y='mean',error_y='std',color='genre'); note='Energy mean ± one standard deviation for independent, unique-track groups. SD describes dispersion, not uncertainty in the mean.'
    elif view=='Normality tests':
        out=table('normality'); out=out[out.feature==feature] if feature in out.feature.values else out; fig=px.bar(out,x='feature',y='statistic',color='test',barmode='group'); note='Shapiro–Wilk, D’Agostino–Pearson, and Anderson–Darling use seeded samples of 5,000 unique tracks. AD uses its 5% critical value, not an invented p-value. Statistics have different scales.'
    elif view=='Q–Q plot':
        x=f.drop_duplicates('track_id')[feature].dropna(); x=x.sample(n=min(5000,len(x)),random_state=SEED)
        if len(x)<3: return empty_figure('At least three values are required.'),out,'Not enough observations for a Q–Q plot.',len(f)
        (theory,ordered),(slope,intercept,_)=stats.probplot(x); out=pd.DataFrame({'theoretical':theory,'observed':ordered,'reference':intercept+slope*theory}); fig=px.scatter(out,x='theoretical',y='observed'); fig.add_scatter(x=theory,y=out.reference,name='Normal reference',mode='lines'); note='Departures from the reference line indicate departures from normality; these filtered descriptive diagnostics do not refit prediction models.'
    elif view=='Regression scores':
        out=table('regression_metrics'); fig=px.bar(out,x='model',y=['rmse','mae','cv_rmse'],barmode='group'); note='Fixed grouped hold-out popularity prediction. OLS, L1, L2, and elastic net all use the same predictors and split. R² is available in the table.'
    elif view=='Coefficients':
        out=table('coefficients'); out=out[out.feature.str.endswith('__'+feature)]; fig=px.bar(out,x='model',y='coefficient',color='model'); note='Compare the selected feature’s coefficient across regularizers. Continuous inputs are standardized; coefficients represent popularity points per training SD, conditional on the other inputs.'
    elif view=='Prediction fit':
        out=table('regression_predictions'); out=out[out.model=='Ridge L2'].sample(n=min(sample_size,len(out[out.model=='Ridge L2'])),random_state=SEED); fig=px.scatter(out,x='actual',y='predicted',opacity=.3); fig.add_scatter(x=[0,100],y=[0,100],name='Perfect prediction',mode='lines'); note='Ridge predictions on held-out rows. Sample-size control changes this view. Unbounded linear predictions are retained rather than clipped.'
    elif view=='VIF':
        out=table('vif'); fig=px.bar(out.sort_values('vif'),x='vif',y='feature',orientation='h',text_auto='.2f'); note='VIF is calculated on training continuous predictors. Full one-hot dummy columns plus an intercept would be singular and are deliberately excluded from this diagnostic.'
    elif view=='Model scores':
        out=table('classification_metrics'); fig=px.bar(out,x='model',y=['accuracy','f1_macro','auc_macro'],barmode='group'); note='Fixed test results for 114 genre classes. Macro averages weight genres equally. High ROC/AUC can coexist with low exact-label accuracy.'
    elif view=='Cross-validation':
        out=table('cv'); out=out[out.model==model]; fig=px.line(out,x='fold',y=['accuracy','f1_macro'],markers=True); note=f'{model}: three GroupKFold development folds. Preprocessing is refit within each fold; test labels never participate.'
    elif view=='ROC curve':
        out=table('roc'); out=out[(out.model==model)&out.genre.isin(['micro',*(genres or [])])]; fig=px.line(out,x='fpr',y='tpr',color='genre'); fig.add_scatter(x=[0,1],y=[0,1],mode='lines',name='Chance'); note='One-vs-rest curves for selected genres plus micro average. This display uses up to 250 stored vertices per curve; AUC metrics use full probabilities.'
    elif view=='Confusion matrix':
        cm=pd.read_csv(RESULTS/f"confusion_{model.lower().replace(' ','_')}.csv",index_col=0); selected=genres or list(cm.index); cm=cm.loc[selected,selected];
        if normalized: cm=cm.div(pd.read_csv(RESULTS/f"confusion_{model.lower().replace(' ','_')}.csv",index_col=0).sum(axis=1).loc[selected].replace(0,np.nan),axis=0)
        out=cm.rename_axis('actual').reset_index(); fig=px.imshow(cm,color_continuous_scale='Greens',text_auto='.2f' if normalized else True,labels={'x':'Predicted genre','y':'Actual genre','color':'Proportion' if normalized else 'Records'}); note='Selected genres form a submatrix; predictions to hidden genres are omitted. Normalization uses full-row support. Clear the genre selector for the complete matrix.'
    elif view=='Feature importance':
        out=table('feature_importance'); fig=px.bar(out.head(20),x='importance',y='feature',orientation='h'); note='Decision-tree impurity importance; correlated features can share or substitute importance. These values do not establish causality.'
    elif view in ['PCA variance','Singular values']:
        out=table('pca_variance'); fig=px.line(out,x='component',y=['explained_variance','cumulative_variance'] if view=='PCA variance' else 'singular_value',markers=True); s=metadata('pca_summary'); note=f"Exploratory PCA on standardized unique tracks: {s['components_90pct']} components reach 90% variance; condition number {s['condition_number']:.2f}. Supervised comparisons fit separate training-only projections."
    elif view=='PCA loadings':
        out=table('pca_loadings').rename(columns={'Unnamed: 0':'feature'}); fig=px.imshow(out.set_index('feature'),text_auto='.2f',color_continuous_scale='RdBu_r',color_continuous_midpoint=0,labels={'x':'Component','y':'Audio feature','color':'Loading'}); note='Loading signs are arbitrary up to a component sign flip. Magnitudes identify which standardized features drive each direction.'
    elif view in ['PCA projection','LDA projection']:
        out=table('supervised_projections'); out=out[out.track_genre.isin(genres)] if genres else out; out=out.sample(n=min(sample_size,len(out)),random_state=SEED); prefix='PC' if view=='PCA projection' else 'LD'; fig=px.scatter(out,x=prefix+'1',y=prefix+'2',color='track_genre',opacity=.45); note='Held-out observations projected using training-fitted transforms. LDA uses training labels; PCA does not.'
    elif view=='Reduction comparison':
        out=table('reduction_comparison'); fig=px.bar(out,x='features',y=['accuracy','f1_macro'],barmode='group'); note='Same fixed decision tree settings: original continuous audio vs PCA at 90% variance vs two LDA dimensions. Categoricals are omitted from all three for comparability.'
    elif view=='Outlier flags':
        out=f[['row_id','track_name',feature]].merge(table('outlier_flags')[['row_id','flagged']],on='row_id'); fig=px.box(out,x='flagged',y=feature,color='flagged',points=False); note='IQR thresholds for duration, tempo, and loudness are fitted only on training rows. Flagged plausible tracks remain in exploration; sensitivity fits exclude them from training.'
    elif view=='Outlier sensitivity':
        out=table('outlier_sensitivity'); fig=px.bar(out,x='variant',y=['accuracy','f1_macro'],barmode='group'); note='Both variants are evaluated on the identical unfiltered test set. Filtering test outliers would make the comparisons answer different questions.'
    elif view=='Cluster selection':
        out=table('cluster_quality'); method='K-means' if cluster_method=='kmeans' else 'GMM (EM)'; out=out[out.method==method]; fig=px.line(out,x='k',y='silhouette' if method=='K-means' else 'bic',markers=True); note='K-means: maximize sampled silhouette and inspect elbow. GMM: minimize BIC across k=2…10. GMM fits diagonal covariance with EM; minimum at the boundary is not a global optimum claim.'
    elif view=='Cluster projection':
        out=table('plot_sample'); out=out[out.track_genre.isin(genres)] if genres else out; out=out.sample(n=min(sample_size,len(out)),random_state=SEED).copy(); out['cluster']=out[cluster_method].astype(str); fig=px.scatter(out,x='PC1',y='PC2',color='cluster',hover_name='track_name',opacity=.5); note='Seeded unique-track sample; genre filter uses its representative first label. Clusters are fitted without genre inputs; a two-PC projection omits variation.'
    elif view=='Cluster profiles':
        out=table('cluster_profiles_'+cluster_method)
        if feature not in out:
            descriptive=DATA.drop_duplicates('track_id')[['track_id',feature]].merge(table('embedding')[['track_id',cluster_method]],on='track_id')
            out=descriptive.groupby(cluster_method)[feature].mean().reset_index().rename(columns={cluster_method:'cluster'})
        fig=px.bar(out,x='cluster',y=feature,color=out.cluster.astype(str)); note=f'Unique-track mean {feature} by cluster, in original units. Cluster numbers are arbitrary labels. Popularity and artist count describe clusters but are not clustering inputs.'
    elif view=='Genre composition':
        out=pd.read_csv(RESULTS/f'cluster_genres_{cluster_method}.csv',index_col=0); out=out[genres] if genres else out; fig=px.imshow(out,color_continuous_scale='Greens',text_auto='.2f',labels={'x':'Genre','y':'Cluster','color':'Weighted proportion'}); out=out.reset_index(); note='Each song contributes total weight one, divided equally among its genre labels. Displaying a subset of genres need not sum to one.'
    if fig is None: fig=empty_figure('Choose an analysis view.')
    return fig,out,note,len(f)

def styled(fig,title):
    fig.update_layout(title=title,template='plotly_white',font={'family':'Arial, sans-serif','size':13,'color':'#203830'},margin={'l':60,'r':25,'t':65,'b':70},paper_bgcolor='white',plot_bgcolor='white',legend={'orientation':'h','y':-0.22,'x':0},colorway=['#117a58','#e2a341','#3978a8','#9b567e','#79743e'])
    fig.update_xaxes(showgrid=True,gridcolor='#e8eeeb',tickformat='.2f',hoverformat='.2f')
    fig.update_yaxes(showgrid=True,gridcolor='#e8eeeb',tickformat='.2f',hoverformat='.2f')
    fig.update_scenes(xaxis_tickformat='.2f',yaxis_tickformat='.2f',zaxis_tickformat='.2f',xaxis_hoverformat='.2f',yaxis_hoverformat='.2f',zaxis_hoverformat='.2f')
    if not fig.layout.xaxis.title.text: fig.update_xaxes(title='Selected category / component')
    if not fig.layout.yaxis.title.text: fig.update_yaxes(title='Value')
    fig.update_traces(hovertemplate=None)
    return fig

@app.callback(Output('main-graph','figure'),Output('result-table','children'),Output('observation','children'),Output('record-count','children'),Output('view-title','children'),Output('download-data','data'),
    Input('view','value'),Input('feature','value'),Input('feature-y','value'),Input('category','value'),Input('genres','value'),Input('popularity','value'),Input('duration','value'),Input('explicit','value'),Input('display','value'),Input('sample-size','value'),Input('model','value'),Input('cluster-method','value'))
def update(*args):
    fig,out,note,count=render_view(*args)
    # All numbers shown to two decimals; underlying downloads retain numeric precision.
    display=out.head(250).copy()
    for c in display:
        if pd.api.types.is_float_dtype(display[c]): display[c]=display[c].map(lambda v:'—' if pd.isna(v) else ('<0.01' if c=='p_value' and 0<=v<.005 else f'{v:.2f}'))
    records=display.astype(object).where(display.notna(),None).to_dict('records')
    component=dash_table.DataTable(data=records,columns=[{'name':str(c),'id':str(c)} for c in display],page_size=8,sort_action='native',style_table={'overflowX':'auto'},style_cell={'textAlign':'left','fontFamily':'Arial','fontSize':'14px','padding':'10px','maxWidth':'250px','overflow':'hidden','textOverflow':'ellipsis'},style_header={'fontWeight':'bold','backgroundColor':'#edf4ef'})
    payload={'view':args[0],'csv':out.to_csv(index=False)}
    return styled(fig,args[0]),component,note,f'{count:,.2f} filtered records',args[0],payload

@app.callback(Output('download','data'),Input('download-button','n_clicks'),State('download-data','data'),prevent_initial_call=True)
def download(_,data): return {'content':data['csv'],'filename':data['view'].lower().replace(' ','_')+'.csv','type':'text/csv'}

@server.route('/health')
def health(): return {'status':'ok','rows':len(DATA)},200

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',8050)),debug=False)
