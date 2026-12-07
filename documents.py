"""[FE/BE] Build individual Word/PDF review copies and group presentation."""
import bootstrap
from bootstrap import ROOT
import json
import textwrap
from html import escape
import numpy as np
import pandas as pd
from tabulate import tabulate
from PIL import Image as PILImage
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image, Table, TableStyle, Preformatted
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from docx import Document
from docx.shared import Inches, Pt
from pptx import Presentation
from pptx.util import Inches as PInches, Pt as PPt
from pptx.dml.color import RGBColor

R=ROOT/'results'; D=ROOT/'deliverables'; F=D/'figures'
def read(name): return pd.read_csv(R/f'{name}.csv')
def meta(name): return json.loads((R/f'{name}.json').read_text(encoding='utf-8'))
def fmt(v,column=''):
    if pd.isna(v): return '—'
    if isinstance(v,(float,np.floating)):
        return '<0.01' if column=='p_value' and 0<=v<.005 else f'{v:.2f}'
    return str(v)

class Report(SimpleDocTemplate):
    def afterFlowable(self,flowable):
        if isinstance(flowable,Paragraph) and flowable.style.name=='Heading1':
            text=flowable.getPlainText(); key='heading'+str(self.seq.nextf('heading'))
            self.canv.bookmarkPage(key)
            self.notify('TOCEntry',(0,text,self.page,key))

def create_report(author,partner,role):
    clean=meta('cleaning'); split=meta('split_summary'); pc=meta('pca_summary'); cluster=meta('clustering_summary')
    metrics=read('classification_metrics'); best=metrics.loc[metrics.f1_macro.idxmax()]
    url=meta('deployment')['url'] if (R/'deployment.json').exists() else 'PENDING — GCP deployment must be verified before submission.'
    catalog=json.loads((F/'catalog.json').read_text(encoding='utf-8'))
    fonts=ROOT/'assets'
    # Use local system fonts where available to preserve Greek letters and minus signs.
    fontpath=ROOT.anchor+'Windows/Fonts/arial.ttf'
    from pathlib import Path
    if Path(fontpath).exists():
        pdfmetrics.registerFont(TTFont('ReportArial',fontpath)); font='ReportArial'
    else: font='Helvetica'
    styles=getSampleStyleSheet()
    for name in ['Normal','BodyText','Title','Heading1','Heading2','Heading3']:
        styles[name].fontName=font
    styles['BodyText'].fontSize=10; styles['BodyText'].leading=14
    styles.add(ParagraphStyle(name='SmallTable',fontName=font,fontSize=7,leading=9))
    styles.add(ParagraphStyle(name='CodeSmall',fontName='Courier',fontSize=5.5,leading=7))
    story=[]; word=Document(); word.styles['Normal'].font.name='Arial'; word.styles['Normal'].font.size=Pt(10)
    tables=[]
    def para(text):
        story.append(Paragraph(escape(str(text)),styles['BodyText'])); story.append(Spacer(1,6)); word.add_paragraph(str(text))
    def heading(text,level=1):
        if level==1 and story: story.append(PageBreak())
        story.append(Paragraph(escape(text),styles['Heading'+str(level)])); word.add_heading(text,level=level)
    def image(path,width=460,maxheight=450):
        w,h=PILImage.open(path).size; scale=min(width/w,maxheight/h)
        story.append(Image(str(path),width=w*scale,height=h*scale)); word.add_picture(str(path),width=Inches(min(6.2,w*scale/72)))
    def table(title,df,observation,maxrows=18):
        number=len(tables)+1; caption=f'Table {number}. {title}'; tables.append(caption)
        story.append(Paragraph(escape(caption),styles['Heading3'])); word.add_heading(caption,level=3)
        selected=df.head(maxrows); display=[[fmt(v,c) for c,v in zip(selected.columns,row)] for row in selected.itertuples(index=False,name=None)]
        cells=[[Paragraph(escape(str(c).replace('_',' ')),styles['SmallTable']) for c in selected.columns]]
        cells += [[Paragraph(escape(x),styles['SmallTable']) for x in row] for row in display]
        t=Table(cells,colWidths=[480/max(1,len(selected.columns))]*len(selected.columns),repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('GRID',(0,0),(-1,-1),.3,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
        story.append(t)
        wt=word.add_table(rows=1,cols=len(selected.columns)); wt.style='Table Grid'
        for i,c in enumerate(selected.columns): wt.rows[0].cells[i].text=str(c)
        for row in display:
            cells=wt.add_row().cells
            for i,v in enumerate(row): cells[i].text=v
        para('Observation: '+observation)
        if len(df)>maxrows: para(f'This table displays {maxrows} of {len(df)} rows; the complete result is supplied as CSV.')
        txt=D/'tables'; txt.mkdir(exist_ok=True)
        (txt/f'{number:02d}.txt').write_text(caption+'\n'+tabulate(display,headers=list(selected.columns),tablefmt='grid',disable_numparse=True)+'\nObservation: '+observation,encoding='utf-8')
    # Cover and indexes.
    para('Public dashboard URL: '+url)
    story.append(Spacer(1,45)); story.append(Paragraph('Spotify Track Analytics',styles['Title'])); word.add_heading('Spotify Track Analytics',0)
    para('CS/STAT 3654 — Introduction to Data Analytics & Visualization — Fall 2026')
    para(f'Individual report prepared for {author}; partner: {partner}.')
    para(f'Assigned role: {role}. Instructor: Dr. Reza Jafari. Report date: December 7, 2026.')
    para('Report and code deadline: December 9, 2026, 11:59 PM America/New_York. Group presentation: December 8, 2026.')
    para('Review copy: each author must verify the assigned contribution statement and add any personal discussion required by the instructor before individual submission. Both copies describe the same shared computation; they do not claim independently performed experiments.')
    heading('Table of contents [FE]')
    toc=TableOfContents(); toc.levelStyles=[ParagraphStyle('toc',fontName=font,fontSize=9,leading=13,leftIndent=0)]; story.append(toc)
    word.add_paragraph('Section headings below provide the contents. In Word, insert/update an automatic table of contents if needed.')
    heading('Table of figures and tables [FE]')
    for i,item in enumerate(catalog,1): para(f'Figure {i}. {item["title"]} — Visualizations section.')
    para('Dashboard screenshots A–H appear in the Dashboard section. Numbered analytical tables appear in the corresponding learning-objective sections; their complete text versions are in deliverables/tables/.')
    # Reserve an index list populated after the tables have been collected.
    table_index_position=len(story)
    heading('Abstract [BE/FE]')
    para(f'This study examines audio characteristics, genre classification, and unsupervised structure in a Spotify track snapshot. Of {clean["raw_rows"]:,} input records, {clean["clean_rows"]:,} remain after exact-duplicate removal, representing {clean["unique_tracks"]:,} distinct track IDs and {clean["genres"]} genre labels. Grouped splitting prevents track-ID leakage. Four classifiers outperform a majority baseline, but the strongest macro-F1 candidate, {best.model}, achieves only {best.accuracy*100:.2f}% exact-genre accuracy. Popularity regression has weak explanatory power. PCA compresses the audio space to {pc["components_90pct"]} dimensions at 90% variance. K-means and EM-fitted Gaussian mixtures yield interpretable audio profiles rather than a recovery of genre taxonomy. A Python Dash dashboard exposes all analyses with controls and downloads.')
    heading('Introduction and dataset [BE/FE]')
    para('Research question: How do Spotify audio characteristics differ across genre labels, and can they classify genres or identify groups of similar music? Industry relevance includes catalog navigation, music discovery, and understanding where audio-only metadata is insufficient. Popularity is a separate descriptive and regression outcome, not evidence of a causal response to audio characteristics.')
    para('The supplied CSV is the Spotify Tracks Dataset attributed to Maharshi Pandya. It contains 20 substantive columns plus an exported index. There are 11 original numerical variables and nine categorical/identifier fields. The data are a snapshot without timestamps. Genre labels overlap across tracks and can mix styles, locations, languages, and contexts. They should not be treated as mutually exclusive ground truth about musical identity.')
    inventory=pd.DataFrame([('track_id','Identifier/group','Never a predictor'),('artists / album_name / track_name','Text','Display; artist count derived'),('track_genre','Categorical target','114-class classification'),('popularity','Numeric 0–100','Separate regression target'),('duration_ms → duration_min','Numeric','Audio predictor; minutes'),('danceability / energy / speechiness','Numeric 0–1','Audio predictors'),('acousticness / instrumentalness','Numeric 0–1','Audio predictors'),('liveness / valence','Numeric 0–1','Audio predictors'),('loudness / tempo','Numeric','dB and BPM predictors'),('explicit / key / mode / time_signature','Categorical','One-hot predictors'),('artist_count','Engineered numeric','Descriptive only')],columns=['fields','type','use'])
    table('Feature inventory [BE]',inventory,'Musical codes are categorical; their numerical representations do not justify treating them as continuous measurements.')
    heading('Data cleaning [BE]')
    para('The pipeline drops the exported index, strips surrounding whitespace, standardizes empty text as missing, removes exact duplicates across substantive columns, validates ranges, and shuffles with seed 3654. Rows with missing target or track ID would be excluded; none required exclusion here. Duration is converted from milliseconds to minutes; artist count splits semicolon-separated names; key/mode labels and fixed popularity bands support display. Feature-range errors become missing rather than fabricated values. Text labels are not genre predictors.')
    table('Cleaning audit [BE]',pd.DataFrame({'measure':['Raw rows','Exact duplicates removed','Missing identity/target removed','Cleaned rows','Unique track IDs','Multiple-genre track IDs','Zero tempo','Zero duration'],'value':[clean['raw_rows'],clean['exact_duplicates_removed'],clean['missing_identity_target_removed'],clean['clean_rows'],clean['unique_tracks'],clean['multi_genre_tracks'],clean['zero_tempo'],clean['zero_duration']]}),'The dataset still exceeds 50,000 observations. Cross-genre duplicate IDs are preserved as labeled records and grouped during splitting.')
    missing=pd.DataFrame({'feature':list(clean['missing_before']),'missing_before':list(clean['missing_before'].values())}); table('Missingness before cleaning [BE]',missing[missing.missing_before>0],'Missing display text is retained as missing; it is not used by the models. Numeric imputers use training medians; categorical missing values map to an unknown level.')
    table('Cleaned head, selected fields [BE]',read('cleaned_head')[['track_id','track_genre','duration_min','energy','tempo']], 'The row order is seeded and shuffled. The complete cleaned head and all columns are exported.',maxrows=5)
    table('Numerical summary statistics [BE]',read('summary')[['feature','count','mean','std','min','25%','50%','75%','max']],'Features use different units; standardized analysis is required before comparing distances or principal-component loadings.')
    heading('Bias and randomization [BE]')
    para(f'The group-random 80/20 split produces {split["development_rows"]:,} development rows and {split["test_rows"]:,} held-out rows. A fixed random sample of 16,000 development track IDs gives {split["training_rows"]:,} training records for every supervised comparison. This controls KNN and cross-validation cost. All 114 classes occur in training and test. Three-fold GroupKFold keeps repeated track IDs together in every fold; preprocessing is refit within each fold. Hyperparameters are fixed in code rather than chosen using test scores. The held-out test is evaluated only after fitting.')
    para(f'No track IDs overlap across the train/test boundary, but {split["shared_artists"]:,} artist names do. Thus these results do not establish generalization to entirely new artists. Balanced genre blocks are a dataset design choice, not market prevalence. Additional bias includes catalog selection, track availability, genre ambiguity, duplicated labels, snapshot popularity, missing demographic context, and possible recording-level duplicates with different IDs. Reported row-level metrics weight songs with multiple labels more than single-label songs; this is a limitation, not solved by grouping alone.')
    table('Plot-sample comparison [BE]',read('sample_comparison'),'The 4,000 unique-track display sample approximates population means but can miss rare tails. Full descriptive data remain available.')
    heading('Statistics and similarity [BE]')
    corr=pd.read_csv(R/'correlation.csv',index_col=0); cov=pd.read_csv(R/'covariance.csv',index_col=0)
    table('Selected Pearson correlations [BE]',corr.loc[['energy','loudness','acousticness'],['energy','loudness','acousticness']].rename_axis('feature').reset_index(),f'Energy and loudness have Pearson correlation {corr.loc["energy","loudness"]:.2f}; correlation measures association, not causality.')
    table('Selected covariance matrix [BE]',cov.loc[['energy','loudness','acousticness'],['energy','loudness','acousticness']].rename_axis('feature').reset_index(),'Covariance depends on units; a large magnitude does not by itself mean stronger association. Full 12-feature matrices are exported.')
    distances=read('distances'); table('Distance summaries [BE]',distances.groupby('metric').distance.agg(['count','mean','min','max']).reset_index(),'Euclidean uses straight-line distance, cityblock sums absolute differences, and cosine compares direction. These are computed among 30 seeded unique tracks after standardizing audio features; different metric scales are not interchangeable.')
    heading('Time series and autocorrelation [BE]')
    para('Not applicable: the dataset has no timestamps, release chronology, or repeated time-indexed observations. CSV row order and popularity ranks are not time axes. Computing ACF on either would fabricate temporal structure. This conditional learning objective is addressed by documenting why no valid correlogram can be produced. The area and line plots elsewhere represent ordered popularity bins, components, cluster counts, or CV folds, not time.')
    heading('Hypothesis testing and normality [BE]')
    para('Three prespecified energy comparisons are reported at alpha=0.05. H0 for Welch’s t-test: classical and techno have equal mean energy; H1: their means differ. H0 for the one-way ANOVA F-test: classical, rock, and techno share one mean; H1: at least one differs. H0 for the variance-ratio F-test: classical and techno have equal variances; H1: variances differ. Track IDs shared across the compared genre groups are excluded, and each remaining ID contributes once. Independence is still imperfect because artist/album dependencies remain.')
    hyp=read('hypotheses'); table('Hypothesis tests [BE]',hyp[['test','statistic','p_value','conclusion']],'Mean-energy equality is rejected, whereas the variance-ratio test does not reject equal variances. P-values displayed as <0.01 include floating-point underflow; they are not exact zero probabilities.')
    t=hyp.iloc[0]; para(f'The classical-minus-techno mean difference is {t.effect:.2f}, with Welch 95% interval [{t.ci_low:.2f}, {t.ci_high:.2f}]. This is a substantial descriptive difference on a 0–1 scale. Statistical significance does not show that a genre label causes energy. ANOVA and variance-F assumptions are weakened by bounded, nonnormal data; the F results should be interpreted cautiously. Multiple tests are exploratory and are not multiplicity-adjusted.')
    table('Energy groups for hypothesis tests [BE]',read('hypothesis_groups'),'The group means provide direction and scale that p-values alone cannot supply.')
    table('Three normality tests [BE]',read('normality'),'Each feature uses a seeded sample of 5,000 unique tracks. Shapiro–Wilk and D’Agostino–Pearson return p-values; Anderson–Darling uses its 5% critical value. Strong rejections do not imply a model requiring normal predictors should be used; the Q–Q plots show the departures.')
    heading('Regression, regularization, and VIF [BE]')
    para('Popularity is the continuous dependent variable. Independent variables are the ten continuous audio/duration features plus one-hot explicit, key, mode, and time signature. OLS is compared with Ridge (L2, alpha=10), Lasso (L1, alpha=0.10), and Elastic Net (alpha=0.10, l1_ratio=0.50). Continuous features are standardized using training means and SDs after median imputation. The same grouped split and training subset are used throughout; three-fold grouped CV reports RMSE. Fixed hyperparameters are demonstrations, not an exhaustive optimization.')
    table('Regression evaluation [BE]',read('regression_metrics'),'RMSE is approximately 22 popularity points, and R² is approximately 0.02. Audio-only models leave almost all popularity variation unexplained; marketing, timing, audience, and artist exposure are absent.')
    coeff=read('coefficients'); selected=coeff[coeff.feature.str.startswith('num__')].pivot(index='feature',columns='model',values='coefficient').reset_index(); table('Continuous-feature regression coefficients [BE]',selected,'Shrinkage changes conditional coefficients; a coefficient is not a causal popularity effect. Continuous coefficients represent popularity points per training SD. All categorical coefficients are exported.')
    table('Variance inflation factors [BE]',read('vif'),'VIF fits each continuous predictor against the others on training data. Full dummy encoding plus an intercept is rank-deficient, so VIF here deliberately describes continuous audio predictors only.')
    heading('PCA/SVD and anomaly detection [BE]')
    para(f'Exploratory PCA fits standardized continuous features of unique tracks. It computes orthogonal directions by SVD; singular values and explained variance are exported. Seven components reach 90% cumulative variance. The condition number, largest divided by smallest singular value, is {pc["condition_number"]:.2f}. A separate training-only PCA and LDA generate held-out projections and a reduced-feature decision-tree comparison. LDA uses labels; PCA does not. The exploratory full-data PCA is never reused for held-out supervised scoring.')
    table('PCA explained variance and singular values [BE]',read('pca_variance'),'The first two dimensions omit substantial variation, so a two-dimensional visualization should not be mistaken for a complete description of model separability.')
    table('Reduction comparison [BE]',read('reduction_comparison'),'The original-audio, PCA, and two-dimensional LDA comparisons use the same tree settings and continuous features only. Dimension reduction is assessed rather than assumed to improve accuracy.')
    table('Training-derived IQR fences [BE]',read('outlier_fences'),'Fences are Q1−1.5×IQR and Q3+1.5×IQR for duration, tempo, and loudness. A flag is not proof of an erroneous track.')
    table('Outlier removal sensitivity [BE]',read('outlier_sensitivity'),'Removing flagged training records lowers accuracy from 14.37% to 13.26% on the identical unfiltered test set. Plausible extremes therefore remain in the main analysis; exact duplicates were the confirmed removable record problem.')
    heading('Classification and model evaluation [BE]')
    para('The dependent variable is track_genre (114 classes). Features exclude popularity, text, track IDs, and the target. KNN uses k=15 and standardized inputs. The decision tree uses max_depth=18 and min_samples_leaf=12. Gaussian Naïve Bayes uses var_smoothing=0.00001. LDA classification uses least-squares shrinkage="auto" to accommodate correlated and one-hot predictors. A majority-class baseline makes the class-count challenge explicit. These are fixed, reproducible candidates.')
    table('Held-out classifier scores [BE]',metrics[['model','accuracy','precision_macro','recall_macro','f1_macro','auc_macro']],'KNN has the highest macro F1 here, while LDA has the highest macro ROC/AUC. Ranking probabilities and choosing exactly one genre are different tasks; overlapping labels limit exact-label performance.')
    table('Grouped cross-validation [BE]',metrics[['model','cv_accuracy_mean','cv_accuracy_sd']],'CV folds use only the sampled development groups and refit all preprocessing. Fold SD describes variability across these three folds; it is not a confidence interval.')
    para('Accuracy counts exact correct labels. Precision, recall, and F1 are macro-averaged across genres. Multiclass AUC is the macro mean of one-vs-rest AUC values from predicted probabilities; the static ROC figure displays micro averaging and is labeled accordingly. Per-genre reports and full confusion matrices are supplied. The dashboard can choose a classifier and genre subset, and normalize confusion rows against full true-class support. A submatrix omits errors to hidden classes.')
    heading('Clustering with K-means and GMM/EM [BE]')
    para('Clustering uses one seeded representative row per unique track ID so repeated genre labels cannot overweight a song. Ten standardized continuous audio features are the inputs; genres and popularity are excluded. Models fit a reproducible sample of 20,000 unique tracks, and silhouette is assessed on a shared 1,500-track sample. Models assign clusters to all unique tracks. K-means uses ten initializations for each k=2…10. GMM uses diagonal covariance, two initializations, covariance regularization, and at most 200 EM iterations; convergence is recorded.')
    para('EM alternates an expectation step that estimates each track’s component responsibilities and a maximization step that updates mixture weights, means, and variances. K-means makes hard assignments under a spherical-distance objective; a GMM estimates a probabilistic mixture. Diagonal GMM components assume conditional feature independence within each component, which is a simplification for correlated audio.')
    table('Clustering model selection [BE]',read('cluster_quality'),'K-means selects k=2 by maximum sampled silhouette (0.24). GMM selects k=10 by minimum BIC within the tested range, but silhouette is only 0.01 after rounding. A boundary BIC minimum calls for caution; it does not prove a global optimum.')
    table('K-means feature profiles [BE]',read('cluster_profiles_kmeans')[['cluster','energy','acousticness','instrumentalness','tempo','duration_min']],'The profiles summarize broad audio differences. Cluster IDs are arbitrary and should not be interpreted as genre names.')
    para('Cluster/genre composition assigns each unique song total weight one distributed equally across its labels. ARI/NMI are exported using a seeded representative first label only; because the source is multilabel, these are limited diagnostics. K-means ARI is 0.00 and GMM ARI is 0.02 after rounding, suggesting these clusters do not recover the supplied genre taxonomy.')
    heading('Static visualizations and observations [FE]')
    para('All figures were produced in Python with matplotlib/seaborn and fixed sampling seeds. Axes, titles, comparison legends where applicable, grids, color bars for heatmaps, and two-decimal floating-point formatting are supplied. Categorical count plots are sorted and labeled. The four-panel opening figure compares features with a shared genre story. Text tables use tabulate; full CSVs retain precision for reproducibility.')
    for i,item in enumerate(catalog,1):
        story.append(PageBreak()); title=f'Figure {i}. {item["title"]} [FE]'; story.append(Paragraph(escape(title),styles['Heading2'])); word.add_heading(title,level=2)
        image(F/item['file']); para('Observation: '+item['observation'])
    heading('Interactive dashboard and deployment [FE]')
    para('The interface uses a basic Bootstrap layout with eight tabs and forty selectable analysis views. Genre, explicit status, popularity, duration, numerical/categorical feature, sample size, classifier, and clustering controls drive Dash callbacks. The popularity and duration range sliders slice descriptive data. Offline evaluation results remain fixed; selecting a model/view/genre changes their displayed comparison without refitting. Each visible chart can be changed through an analysis-view control; the corresponding results table and CSV download update together.')
    para('Required components include Container, Row/Col, Card/Header/Body, Tabs/Tab, Select, RadioItems, Checklist, DropdownMenu, Button, Tooltip, Badge, Spinner, Navbar, Graph, Slider/RangeSlider, Download, and HTML headings/divisions/images. Tables page and sort. All forty analysis renderers and empty-filter cases are programmatically checked. Live browser verification exercises controls, CSV download, desktop tabs, and a mobile layout; screenshots below come from the running app.')
    screens=['explore','data','statistics','inference','regression','classification','structure','clusters']
    for i,key in enumerate(screens):
        path=D/'screenshots'/f'{key}.png'
        if path.exists():
            story.append(PageBreak()); para(f'Screenshot {chr(65+i)}. {key.title()} tab [FE]'); image(path,maxheight=530)
            para('Observation: The selected analysis, explanatory text, plot, and downloadable result table are grouped together. Sidebar filters affect descriptive views, while fixed evaluation views identify their own populations.')
    para('Deployment uses a Python Docker image and Gunicorn, listening on Cloud Run’s PORT environment variable. The image includes precomputed results, not credentials or model-training dependencies at request time. The service is configured for zero minimum instances, at most two instances, and a 2 GiB memory limit. The deployment script checks /health and writes the verified URL used on the cover. Source deployment and public access follow Google Cloud documentation listed in References.')
    para('Current verified deployment status: '+url)
    heading('Conclusion and contribution statement [BE/FE]')
    para('Audio features reveal substantial genre-level differences but do not reliably identify one of 114 overlapping labels. Grouped validation reduces track-ID leakage, and the modest classification performance is more credible than a split that repeats songs across partitions. Popularity is largely unexplained by these inputs. PCA and clustering provide compact descriptive views, with limitations from discarded dimensions and model assumptions. Future work could use multilabel evaluation, artist-disjoint splits, recording-level deduplication, richer metadata, and training-only hyperparameter selection.')
    para(f'Assigned contribution statement for {author}: {role}. The proposal assigns Bradley Fisher to data loading, cleaning, statistics, transformations, modeling, and result exports [BE], and Srinathan Raghunathan to static plots, Dash layout/callbacks, styling, Docker, and GCP deployment [FE]. Both review integration, results, report, and presentation. This statement records assigned roles; each student must confirm their actual contribution and any required tool-use disclosure before submission.')
    heading('References [BE/FE]')
    references=[
        'Pandya, M. (n.d.). Spotify Tracks Dataset [Data set]. Kaggle. https://www.kaggle.com/datasets/maharshipandya/-spotify-tracks-dataset',
        'Pandya, M. (n.d.). Spotify Tracks Dataset [Data set]. Hugging Face. https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset',
        'The pandas development team. (n.d.). pandas documentation. https://pandas.pydata.org/docs/',
        'SciPy contributors. (n.d.). Statistical functions (scipy.stats). https://docs.scipy.org/doc/scipy/reference/stats.html',
        'Scikit-learn developers. (n.d.). User guide. https://scikit-learn.org/stable/user_guide.html',
        'Plotly. (n.d.). Dash documentation. https://dash.plotly.com/',
        'Faculty. (n.d.). Dash Bootstrap Components documentation. https://www.dash-bootstrap-components.com/',
        'Google Cloud. (n.d.). Deploy services from source code. https://docs.cloud.google.com/run/docs/deploying-source-code',
        'Google Cloud. (n.d.). Allowing public (unauthenticated) access. https://docs.cloud.google.com/run/docs/authenticating/public',
        'Jafari, R. (2026). CS/STAT 3654 term project requirements [Course handout supplied as needs.txt].',
        'Fisher, B., & Raghunathan, S. (2026). Spotify track analytics: Phase 1 term project proposal [Unpublished course proposal].']
    for ref in references: para(ref)
    para('The handout says “API format”; references use conventional author/date/source/URL formatting. Confirm whether the instructor intended APA.')
    heading('Appendix: Python code [BE/FE]')
    para('The submission includes executable .py files. Ownership tags identify backend computation and frontend rendering. This appendix contains all project Python source, including reproducibility, verification, and document generation; dependency packages are excluded.')
    for path in sorted(ROOT.glob('*.py')):
        tag='FE' if path.name in ['app.py','figures.py','browser_check.py'] else 'BE/FE' if path.name in ['documents.py','verify.py'] else 'BE'
        story.append(Paragraph(escape(f'{path.name} [{tag}]'),styles['Heading2'])); word.add_heading(f'{path.name} [{tag}]',level=2)
        lines=[]
        for line in path.read_text(encoding='utf-8').splitlines():
            lines.extend(textwrap.wrap(line,width=135,replace_whitespace=False,drop_whitespace=False) or [''])
        for i in range(0,len(lines),48): story.append(Preformatted('\n'.join(lines[i:i+48]),styles['CodeSmall'])); story.append(Spacer(1,6))
        for i in range(0,len(lines),100):
            p=word.add_paragraph('\n'.join(lines[i:i+100])); p.style='No Spacing'
            for run in p.runs: run.font.name='Courier New'; run.font.size=Pt(6)
    index=[Paragraph(escape(t),styles['BodyText']) for t in tables]
    story[table_index_position:table_index_position]=index
    word.add_heading('Table index [FE]',level=1)
    for t in tables: word.add_paragraph(t)
    stem=author.split()[0]+'_'+author.split()[-1]+'_Report'
    def footer(canvas,doc):
        canvas.setFont(font,8); canvas.drawString(54,30,'Spotify Track Analytics | '+author); canvas.drawRightString(558,30,str(doc.page))
    Report(str(D/(stem+'.pdf')),pagesize=(612,792),leftMargin=54,rightMargin=54,topMargin=45,bottomMargin=45,title='Spotify Track Analytics',author=author).multiBuild(story,onFirstPage=footer,onLaterPages=footer)
    word.save(D/(stem+'.docx'))
    print('Created',stem,flush=True)

def create_slides():
    prs=Presentation(); prs.slide_width=PInches(13.333); prs.slide_height=PInches(7.5)
    m=read('classification_metrics'); best=m.loc[m.f1_macro.idxmax()]
    url=meta('deployment')['url'] if (R/'deployment.json').exists() else 'Local demo: http://127.0.0.1:8050 — public GCP URL pending'
    deck=[
      ('Spotify Track Analytics [FE/BE]',['CS/STAT 3654 · Bradley Fisher and Srinathan Raghunathan','Research question: How do audio features vary across genres?','Can audio classify genre and reveal natural groups?',url],None,'1 minute. Introduce assigned roles and the research question. State that this is an observational catalog study.'),
      ('Dataset and scope [BE]',['114,000 source rows; 113,550 after cleaning','89,741 unique tracks; 114 genre labels','Popularity is a separate regression outcome','Tracks may appear under several genre labels.'],None,'1 minute. Explain why records and songs are different units. Mention identifiers and text are excluded from model inputs.'),
      ('Cleaning and reproducibility [BE]',['450 exact duplicates removed','Duration converted to minutes; categories standardized','Training-fitted imputation, encoding, and scaling','Fixed seed 3654 and exported audit tables'],None,'1 minute. Explain why extreme but plausible tracks were retained. Missing text is not a prediction input.'),
      ('Validation and bias [BE]',['80/20 split grouped by track ID','16,000-track training subset; 3-fold grouped CV','Zero track-ID overlap; 5,428 artist names overlap','Balanced genre blocks are not listening-market shares.'],'24_cv.png','1.5 minutes. Explain the computational sample and held-out test. Artist-disjoint generalization remains untested.'),
      ('Exploratory comparisons [FE]',['Distributions overlap despite different group averages','Compare energy, duration, tempo, and danceability'],'01_distribution_story.png','1 minute. Contrast classical and techno. Do not claim all members of a genre share one musical profile.'),
      ('Statistics and hypothesis tests [BE]',['Energy and loudness are related','Classical–techno mean energy difference: −0.55','Welch t and ANOVA reject equal means (p < 0.01)','Variance F does not reject (p = 0.20).'],'07_correlation.png','1.5 minutes. Explain independent unique-track groups and cross-membership exclusion. Bounded nonnormal energy weakens F-test assumptions.'),
      ('Normality and time applicability [BE]',['Three tests: Shapiro–Wilk, D’Agostino–Pearson, Anderson–Darling','Seeded samples of 5,000 unique tracks','No timestamps: ACF is not applicable.'],'08_qq.png','1 minute. Show how Q–Q shape complements p-values. CSV row order must not be used as a fake chronology.'),
      ('Popularity regression [BE]',['OLS, L1, L2, and elastic net use the same split','Held-out RMSE ≈ 22.13 popularity points','R² ≈ 0.02: audio explains little popularity variation','VIF checks related continuous predictors.'],'21_regression.png','1 minute. Explain omitted exposure and artist factors. Regularization cannot manufacture missing information.'),
      ('PCA and outlier sensitivity [BE]',['Seven PCs reach 90% variance','Condition number: 4.54','PCA and LDA supervised comparisons fit training only','IQR removal reduced tree accuracy: 14.37% → 13.26%.'],'15_pca.png','1 minute. Distinguish exploratory full-data PCA from training-only transforms used for test evaluation.'),
      ('Genre classifiers [BE]',['KNN, decision tree, Naïve Bayes, and LDA','KNN accuracy: 15.04%; majority baseline: 0.79%','Overlapping labels make exact-genre prediction difficult.'],'18_classifiers.png','1.5 minutes. Point out macro F1, accuracy, and probability ranking answer different questions. Results are fixed candidates, not optimized scores.'),
      ('ROC and errors [BE/FE]',['One-vs-rest probabilities; macro AUC in tables','Static curve is micro-averaged and labeled','Full confusion matrices are available in the dashboard.'],'19_roc.png','1 minute. Explain why many negatives across 114 classes can yield strong AUC despite modest exact classification.'),
      ('K-means and GMM/EM [BE]',['Unique-track clustering; no genre inputs','K-means: k=2, silhouette 0.24','GMM: lowest tested BIC at k=10; weak silhouette','EM alternates responsibilities and parameter updates.'],'16_cluster_selection.png','1.5 minutes. BIC minimum is at the search boundary, so do not claim ten is globally optimal. Explain diagonal covariance.'),
      ('Cluster interpretation [BE/FE]',['Clusters describe broad audio profiles','They do not reconstruct the 114-genre taxonomy','Genre proportions split each song’s weight across its labels.'],'17_clusters.png','1 minute. Show overlap and explain the limitations of projecting ten features onto two PCs.'),
      ('Live dashboard demonstration [FE]',['Change genre, feature, popularity and duration filters','Inspect classifier ROC and normalized confusion matrix','Switch PCA/LDA and K-means/GMM views','Download the displayed result table.'],None,'3 minutes. Open the live URL. Demonstrate the popularity slider reducing record count, then reset. Show one analytical model selector and CSV download. Use local server fallback if network fails.'),
      ('Conclusions and limitations [BE/FE]',['Audio profiles differ across genres, with overlap','Genre prediction is modest; popularity prediction is weak','Grouped validation prevents repeated-track leakage','Future work: multilabel targets and artist-disjoint validation.'],None,'1 minute. State the principal findings plainly. Mention the team roles, reproducibility scripts, and questions.')]
    script=[]
    for i,(title,bullets,figure,notes) in enumerate(deck,1):
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        box=slide.shapes.add_textbox(PInches(.5),PInches(.3),PInches(12.3),PInches(.7)); box.text_frame.text=title
        for run in box.text_frame.paragraphs[0].runs: run.font.size=PPt(28); run.font.bold=True
        width=4.6 if figure else 11.8
        body=slide.shapes.add_textbox(PInches(.6),PInches(1.2),PInches(width),PInches(5.6)).text_frame; body.word_wrap=True
        for j,text in enumerate(bullets):
            p=body.paragraphs[0] if j==0 else body.add_paragraph(); p.text=text; p.font.size=PPt(21); p.space_after=PPt(22)
        if figure:
            path=F/figure; w,h=PILImage.open(path).size; scale=min(7.2/w,5.5/h)
            slide.shapes.add_picture(str(path),PInches(5.5),PInches(1.3),width=PInches(w*scale),height=PInches(h*scale))
        foot=slide.shapes.add_textbox(PInches(.5),PInches(7.05),PInches(12.3),PInches(.3)); foot.text_frame.text=f'CS/STAT 3654 | Fisher & Raghunathan | {i}'; foot.text_frame.paragraphs[0].font.size=PPt(10)
        slide.notes_slide.notes_text_frame.text=notes
        script.append(f'Slide {i}: {title}\n'+notes+'\n')
    prs.save(D/'Spotify_Analytics_Presentation.pptx')
    (D/'presentation_notes.txt').write_text('\n'.join(script)+'\nTarget duration: approximately 18–20 minutes, including the live demonstration. Rehearse and shorten as needed.\n',encoding='utf-8')
    print('Created presentation and speaker notes.',flush=True)

def main():
    D.mkdir(exist_ok=True)
    create_report('Bradley Fisher','Srinathan Raghunathan','Back end [BE]: data cleaning, statistics, modeling, validation, and analytics exports')
    create_report('Srinathan Raghunathan','Bradley Fisher','Front end [FE]: plots, dashboard controls/callbacks, integration, containerization, and deployment')
    create_slides()

if __name__=='__main__': main()
