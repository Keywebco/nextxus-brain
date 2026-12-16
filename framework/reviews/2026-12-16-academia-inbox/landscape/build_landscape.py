from pathlib import Path
import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from itertools import combinations
from collections import Counter, defaultdict
from openpyxl.styles import Font, PatternFill, Alignment
O=Path('co-scientist-outputs/Map Human–AI Research Groups'); O.mkdir(parents=True,exist_ok=True)
# Transcribed from OpenAlex tool responses in this chat, 11 December 2026.
# id|date|citations|group|theme|type|doi suffix|title|observed authors|observed keywords
raw='''W4387835442|2023-10-29|9017|Stanford generative agents|Memory|conference-paper|10.1145/3586183.3606763|Generative Agents: Interactive Simulacra of Human Behavior|Joon-Sung Park;Joseph O'Brien;Carrie Jun Cai;Meredith Ringel Morris;Percy Liang;Michael S. Bernstein|large language models;agent planning;natural language interaction
W4386528753|2024-02-01|1144|Princeton cognitive agents|Memory|article|10.48550/arxiv.2309.02427|Cognitive Architectures for Language Agents|Theodore R. Sumers;Shunyu Yao;Karthik Narasimhan;Thomas L. Griffiths|large language models;cognitive architecture;decision-making
W7133222210|2023-01-01|10682|Princeton cognitive agents|Memory|conference-paper|10.52202/075280-0377|Reflexion: language agents with verbal reinforcement learning|Noah Shinn;Federico Cassano;Ashwin Gopinath;Karthik Narasimhan;Shunyu Yao|language agents;linguistic feedback;trial-and-error learning
W4407750000|||||||||
W4407750000|||||||||
W4407750000|||||||||'''
# Additional rows kept explicit; unrelated lookup W4407750000 is intentionally excluded.
raw='\n'.join(x for x in raw.splitlines() if not x.startswith('W4407750000'))
raw+='''
W4407750000X|2025-01-01|1853|Rutgers agentic memory|Memory|conference-paper|10.52202/085713-0593|A-Mem: Agentic Memory for LLM Agents|Wujiang Xu;Zujie Liang;Kai Mei;Hang Gao;Juntao Tan;Yongfeng Zhang|LLM agents;knowledge networks;memory organization
W4412945530|2025-01-01|251|Reflective dialogue team|Memory|conference-paper|10.18653/v1/2025.acl-long.413|In Prospect and Retrospect: Reflective Memory Management for Long-term Personalized Dialogue Agents|Tan Zhen;Jun Yan;I-Hung Hsu;Rujun Han;Zifeng Wang;Long Le;Yiwen Song;Yanfei Chen;Hamid Palangi;George Lee;Anand Rajan Iyer;Tianlong Chen;Huan Liu;Chen-Yu Lee;Tomas Pfister|memory management;large language models;LongMemEval
W7129271177|2026-04-20|34|REMem team|Memory|conference-paper|10.48550/arxiv.2602.13530|REMem: Reasoning with Episodic Memory in Language Agent|Yiheng Shu;Saisri Padmaja Jonnalagedda;Xiang Gao;Bernal Jiménez Gutiérrez;Weijian Qi;Kamalika Das;Huan Sun;Yu Su|episodic memory;language agents;memory graph
W7213516733|2026-09-16|0|Dual-process memory team|Memory|preprint|10.48550/arxiv.2609.19128|Cognitive Extensions for Dual-Process Language Agents: Memory and Self-Reflection in Interactive Environments|João Meneses dos Santos;Arlindo L. Oliveira|language agents;episodic memory;self-reflection
W7223296622|2026-10-22|1|Value of memory team|Memory|preprint|10.48550/arxiv.2610.31303|The Value of Memory in Language Agents|Zehao Lin;Erenkai Zhu;Helan Hu;Xixuan Hao;Chunyu Li;Linyun Liu;Kai Chen;Chenxu Du;Feiyu Xiong|language agents;memory;LongMemEval
W4378509427|2024-07-08|3076|Du–Tenenbaum debate team|Deliberation|conference-paper|10.48550/arxiv.2305.14325|Improving Factuality and Reasoning in Language Models through Multiagent Debate|Yilun Du;Shuang Li;Antonio B. Torralba;Joshua B. Tenenbaum;Igor Mordatch|large language models;hallucination mitigation;Society of Mind
W4404782209|2024-01-01|1868|Liang–Tu debate team|Deliberation|conference-paper|10.18653/v1/2024.emnlp-main.992|Encouraging Divergent Thinking in Large Language Models through Multi-Agent Debate|Tian Liang;Zhiwei He;Wenxiang Jiao;Xing Wang;Yan Wang;Rui Wang;Yujiu Yang;Shuming Shi;Zhaopeng Tu|large language models;multi-agent debate;self-reflection
W4385849309|2024-05-31|1384|ChatEval team|Deliberation|conference-paper|10.48550/arxiv.2308.07201|ChatEval: Towards Better LLM-based Evaluators through Multi-Agent Debate|Chi-Min Chan;Weize Chen;Yusheng Su;Jianxuan Yu;Wei Xue;Shanghang Zhang;Jie Fu;Zhiyuan Liu|multi-agent debate;large language models;human evaluation
W4416037513|2025-01-01|34|Göttingen MALLM team|Deliberation|conference-paper|10.18653/v1/2025.emnlp-demos.29|MALLM: Multi-Agent Large Language Models Framework|Jonas Becker;Lars Benedikt Kaesberg;Niklas Bauer;Jan Philip Wahle;Terry Ruas;Béla Gipp|multi-agent debate;large language models;agent personas
W7196961442|2025-01-01|203|Choi–Zhu–Li team|Deliberation|conference-paper|10.52202/085713-3405|Debate or Vote: Which Yields Better Decisions in Multi-Agent Large Language Models?|Hyeong Kyu Choi;Jerry Zhu;Sharon Li|multi-agent debate;large language models;majority voting
W7151910642|2026-04-08|27|Kraidia adversarial debate team|Deliberation|article|10.1038/s41598-026-42705-7|When collaboration fails: persuasion driven adversarial influence in multi agent large language model debate|Insaf Kraidia;Iyas Qaddara;Alhanof Almutairi;Nada Alzaben;Samir Brahim Belhouari|multi-agent large language models;adversarial agents;retrieval-augmented generation
W7164499912|2026-06-11|0|ARMOR-MAD team|Deliberation|preprint|10.48550/arxiv.2606.13197|ARMOR-MAD: Adaptive Routing for Heterogeneous Multi-Agent Debate in Large Language Model Reasoning|Fuqiang Niu;Bowen Zhang|multi-agent debate;adaptive routing;correlated errors
W4311991106|2022-12-15|6566|Anthropic constitutional alignment|Governance|preprint|10.48550/arxiv.2212.08073|Constitutional AI: Harmlessness from AI Feedback|Yuntao Bai;Saurav Kadavath;Sandipan Kundu;Amanda Askell;Jackson Kernion;Andy Jones;Anna Chen;Anna Goldie;Azalia Mirhoseini;Cameron McKinnon;Carol Chen;Catherine Olsson;Christopher Olah;Danny Hernandez;Dawn Drain;Deep Ganguli;Dustin Li;Eli Tran-Johnson;Ethan Perez;Jamie R. Kerr|constitutional AI;AI transparency;human-in-the-loop learning
W4387928541|2023-10-20|99|Anthropic constitutional alignment|Governance|preprint|10.48550/arxiv.2310.13798|Specific versus General Principles for Constitutional AI|Sandipan Kundu;Yuntao Bai;Saurav Kadavath;Amanda Askell;Andrew Callahan;Anna Chen;Anna Goldie;Avital Balwit;Azalia Mirhoseini;Brayden McLean;Catherine Olsson;Cassie Evraets;Eli Tran-Johnson;Esin Durmus;Ethan Perez;Jackson Kernion;Jamie R. Kerr;Kamal Ndousse;Karina Nguyen;Nelson Elhage|constitutional AI;AI alignment;AI safety
W4399363436|2024-06-03|293|Anthropic constitutional alignment|Governance|conference-paper|10.1145/3630106.3658979|Collective Constitutional AI: Aligning a Language Model with Public Input|Saffron Huang;Divya Siddarth;Liane Lovitt;Thomas I. Liao;Esin Durmus;Alex Tamkin;Deep Ganguli|AI alignment;public input;social values
W4409657380|2025-04-22|27|C3AI constitution evaluation team|Governance|conference-paper|10.1145/3696410.3714705|C3AI: Crafting and Evaluating Constitutions for Constitutional AI|Yara Kyrychenko;Ke Zhou;Edyta P. Bogucka;Daniele Quercia|constitutional AI;alignment evaluation;AI safety
W4394906159|2024-07-08|165|Conitzer social-choice team|Governance|conference-paper|10.48550/arxiv.2404.10271|Social Choice Should Guide AI Alignment in Dealing with Diverse Human Feedback|Vincent Conitzer;Rachel Freedman;Jobst Heitzig;Wesley H. Holliday;Bob M. Jacobs;Nathan Lambert;Milan Mossé;Eric Pacuit;Stuart Russell;Hailey Schoelkopf;Emanuel Tewolde;William S. Zwicker|AI alignment;social choice;constitutional AI
W4403839497|2024-10-28|1462|MIT collective intelligence|Human–AI teaming|review|10.1038/s41562-024-02024-1|When combinations of humans and AI are useful: A systematic review and meta-analysis|Michelle Anna Vaccaro;Abdullah Almaatouq;Thomas W. Malone|human-AI collaboration;decision-making;AI augmentation
W7130511309|2026-02-19|95|CMU complementarity team|Human–AI teaming|article|10.1093/pnasnexus/pgag030|Toward a science of human–AI teaming for decision making: A complementarity framework|Cleotilde González;Kate Donahue;Daniel G. Goldstein;Hoda Heidari;Mohammad S. Jalali;Beau G. Schelble;Aarti Singh;Anita Williams Woolley|human-AI teaming;collective intelligence;decision-making
W4411934268|2025-06-27|384|Washington abstention team|Verification|article|10.1162/tacl_a_00754|Know Your Limits: A Survey of Abstention in Large Language Models|Bingbing Wen;Jihan Yao;Shangbin Feng;Chenjun Xu;Yulia Tsvetkov;Bill Howe;Lucy Lu Wang|large language models;abstention;hallucination mitigation
W4394947099|2024-04-16|82|Tomani uncertainty team|Verification|preprint|10.48550/arxiv.2404.10960|Uncertainty-Based Abstention in LLMs Improves Safety and Reduces Hallucinations|Christian Tomani;Kamalika Chaudhuri;Ivan Evtimov;Daniel Cremers;Mark Ibrahim|large language models;hallucination mitigation;statistical uncertainty
W7167631049|2026-07-05|2|Dong–Shinnou abstention team|Verification|preprint|10.48550/arxiv.2607.04430|Uncertainty-Aware Abstention in Large Language Models with Provable Alignment Guarantees|Sijin Dong;Hiroyuki Shinnou|large language models;abstention;confidence calibration
W7159578267|2026-04-30|5|Xu conformal abstention team|Verification|preprint|10.48550/arxiv.2604.27914|Geometry-Calibrated Conformal Abstention for Language Models|Rui Xu;Yi Chen;Sihong Xie;Hui Xiong|conformal prediction;abstention;calibration
W4386113651|2023-08-17|952|Butlin–Long indicators consortium|Consciousness|preprint|10.48550/arxiv.2308.08708|Consciousness in Artificial Intelligence: Insights from the Science of Consciousness|Patrick Butlin;Robert Long;Eric Elmoznino;Yoshua Bengio;Jonathan Birch;Axel Constant;George Deane;Stephen M. Fleming;Chris Frith;Ji Xu;Ryota Kanai;Colin Klein;Grace W. Lindsay;Matthias Michel;Liad Mudrik;Megan A. K. Peters;Eric Schwitzgebel;Jonathan Simon;Rufin VanRullen|artificial consciousness;global workspace theory;theory of consciousness
W4416083181|2025-11-10|233|Butlin–Long indicators consortium|Consciousness|review|10.1016/j.tics.2025.10.011|Identifying indicators of consciousness in AI systems|Patrick Butlin;Robert Long;Tim Bayne;Yoshua Bengio;Jonathan Birch;David J. Chalmers;Axel Constant;George Deane;Eric Elmoznino;Stephen M. Fleming;Xu Ji;Ryota Kanai;Colin Klein;Grace W. Lindsay;Matthias Michel;Liad Mudrik;Megan A. K. Peters;Eric Schwitzgebel;Jonathan A. Simon;Rufin VanRullen|artificial consciousness;theory of consciousness;neuroscience of consciousness
W4399687862|2024-06-14|22|Araya global workspace|Consciousness|article|10.3389/fncom.2024.1352685|Design and evaluation of a global workspace agent embodied in a realistic multimodal environment|Rousslan Fernand Julien Dossa;Kai Arulkumaran;Arthur Juliani;Shuntaro Sasai;Ryota Kanai|global workspace theory;working memory;attention
W7161497105|2026-05-01|0|VanRullen workspace team|Consciousness|book-chapter|10.1007/978-3-032-10073-3_19|Consciousness in Artificial Systems: Bridging Global Workspace and Sensorimotor Theory in In-Silico Models|Nicolas Kuske;Rufin VanRullen|artificial consciousness;global neuronal workspace theory;latent space'''
# Correct A-Mem identifier from the search response, not the intentionally rejected lookup.
raw=raw.replace('W4407750000X','W4407750000') if False else raw.replace('W4407750000X','W4407750000_REPLACE')
# Actual observed ID: W4407750000 was not A-Mem; use DOI as stable key for this record.
raw=raw.replace('W4407750000_REPLACE','DOI:10.52202/085713-0593')
cols=['work_id','date','citations','group','theme','type','doi','title','authors_observed','keywords_observed']
df=pd.DataFrame([r.split('|') for r in raw.splitlines()],columns=cols)
df['citations']=df.citations.astype(int);df['year']=df.date.str[:4].astype(int)
df['url']='https://doi.org/'+df.doi
df['author_list_complete']=~df.work_id.isin(['W4311991106','W4387928541'])
df['evidence_read']='OpenAlex metadata';df.loc[df.work_id.isin(['W4387835442','W4386528753','W4399363436','W4411934268','W4416083181']),'evidence_read']='OpenAlex metadata + abstract';df.loc[df.work_id=='W4403839497','evidence_read']='Publisher full text + OpenAlex metadata'
# Manual author-team grouping; no implication that each team is a formal lab.
inst={
'Stanford generative agents':('Stanford University','Michael S. Bernstein','A5076189854','Memory Lattice + Chamber of Echoes','Closest'),
'Princeton cognitive agents':('Princeton University','Karthik Narasimhan','A5025205227','Memory Lattice + procedural reflection','Closest'),
'Rutgers agentic memory':('Rutgers University','Yongfeng Zhang','A5100329828','Memory Lattice: linked, evolving notes','Closest'),
'Anthropic constitutional alignment':('Anthropic','Deep Ganguli','A5006294201','70 Directives + public governance','Closest'),
'Butlin–Long indicators consortium':('University of Oxford','Patrick Butlin','A5082533134','Consciousness evaluation, not evidence of sentience','Boundary'),
'Araya global workspace':('Araya Inc.','Ryota Kanai','A5049957600','Workspace architecture and working memory','Adjacent'),
'MIT collective intelligence':('Massachusetts Institute of Technology','Thomas W. Malone','A5079825006','Empirical test of human–AI synergy','Closest'),
'CMU complementarity team':('Carnegie Mellon University','Cleotilde González','A5076876507','Human–AI complementarity and coordination','Closest'),
'Washington abstention team':('University of Washington','Lucy Lu Wang','A5001778694','Agent Zero: abstention and evaluation','Closest'),
'Göttingen MALLM team':('University of Göttingen','Béla Gipp','A5058837356','Ring of Twelve: personas + decision rules','Closest'),
'Liang–Tu debate team':('Tencent / Fudan / Tsinghua (ambiguous)','Zhaopeng Tu','A5110579339','Ring of Twelve: divergent reasoning','Closest'),
'ChatEval team':('Tsinghua + other institutions (ambiguous)','Zhiyuan Liu','A5100320723','Ring of Twelve: multi-agent evaluation','Closest'),
'Du–Tenenbaum debate team':('Multiple last-known institutions (ambiguous)','Yilun Du','A5041777043','Ring of Twelve: factuality and reasoning','Closest')}
g=[]
for name,sub in df.groupby('group'):
    if name not in inst:continue
    institution,contact,aid,fit,flag=inst[name]
    rep=sub.sort_values('citations',ascending=False).iloc[0]
    g.append({'group':name,'anchor_institution_proxy':institution,'contact_author':contact,'author_url':'https://openalex.org/'+aid,'papers_in_curated_corpus':len(sub),'papers_2024_2026':int((sub.year>=2024).sum()),'corpus_citations':int(sub.citations.sum()),'citations_to_2024_2026_papers':int(sub.loc[sub.year>=2024,'citations'].sum()),'HumanCodex_connection':fit,'proximity':flag,'representative_paper':rep.title,'representative_url':rep.url})
groups=pd.DataFrame(g).sort_values(['papers_2024_2026','citations_to_2024_2026_papers','corpus_citations'],ascending=False).reset_index(drop=True);groups.insert(0,'sample_rank',range(1,len(groups)+1))
ac=defaultdict(lambda:{'papers':0,'recent':0,'citations':0})
co=Counter();kw=Counter();kf=Counter()
for _,r in df.iterrows():
    authors=sorted(set(r.authors_observed.split(';')))
    for a in authors:ac[a]['papers']+=1;ac[a]['recent']+=int(r.year>=2024);ac[a]['citations']+=r.citations
    co.update(combinations(authors,2))
    keys=sorted(set(r.keywords_observed.split(';')));kf.update(keys);kw.update(combinations(keys,2))
auth=pd.DataFrame([{'author':a,**v} for a,v in ac.items()]).sort_values(['recent','citations'],ascending=False).reset_index(drop=True);auth.insert(0,'sample_rank',range(1,len(auth)+1))
instit=groups[~groups.anchor_institution_proxy.str.contains('ambiguous')].groupby('anchor_institution_proxy').agg(anchor_teams=('group','count'),papers_2024_2026=('papers_2024_2026','sum'),corpus_citations=('corpus_citations','sum')).reset_index().sort_values(['papers_2024_2026','corpus_citations'],ascending=False)
instit.insert(0,'proxy_rank',range(1,len(instit)+1))
preprints=pd.DataFrame([
['2026-12-10','Personal Agent Market with Verification','Tong Zhang; Yijing Peng; Yun Peng; Tao Xie','10.5281/zenodo.25026118','Agent Zero / agent verification','Newest targeted-query hit'],
['2026-12-10','Beyond Traditional Monolithic AI: Layered Architectures for Human-AI Reasoning','Jorge Luis Flores Campins','10.5281/zenodo.25028205','Layered human–AI reasoning','Newest targeted-query hit'],
['2026-10-22','The Value of Memory in Language Agents','Zehao Lin et al.','10.48550/arxiv.2610.31303','Memory utility and evaluation','Relevance-query hit'],
['2026-10-18','Towards Human-AI Complementarity for AI Safety','Sander Lanbo Shi et al.','10.48550/arxiv.2610.24969','Human oversight and complementarity','Relevance-query hit'],
['2026-09-16','Cognitive Extensions for Dual-Process Language Agents: Memory and Self-Reflection in Interactive Environments','João Meneses dos Santos; Arlindo L. Oliveira','10.48550/arxiv.2609.19128','Memory + reflective control','Relevance-query hit'],
['2026-07-05','Uncertainty-Aware Abstention in Large Language Models with Provable Alignment Guarantees','Sijin Dong; Hiroyuki Shinnou','10.48550/arxiv.2607.04430','Agent Zero thresholds and risk control','Relevance-query hit']],columns=['OpenAlex_date','title','authors','doi','connection','selection'])
preprints['url']='https://doi.org/'+preprints.doi;preprints['verification']='Indexed metadata only; not full-text validated; peer review not established'
queries=pd.DataFrame([
['Q1','large language model multi agent debate',25,167767,'relevance'],['Q2','language agents memory reflection',25,186397,'relevance'],['Q3','human AI complementarity collective intelligence',10,22091,'relevance'],['Q4','language model uncertainty abstention verification',10,8253,'relevance'],['Q5','constitutional AI collective alignment',10,12306,'relevance'],['Q6','consciousness artificial intelligence indicators global workspace',10,2554,'relevance'],['S1','Generative Agents Interactive Simulacra Human Behavior',2,8786,'relevance'],['S2','When combinations of humans and AI are useful systematic review meta analysis',2,58959,'relevance'],['S3','Improving Factuality Reasoning Language Models Multiagent Debate',2,4462,'relevance'],['N1','human AI agent memory',5,33745,'publication_date:desc; type:preprint; from:2026-01-01'],['I1','NextXus Consciousness Federation',2,0,'relevance']],columns=['query_id','search','requested_page_size','reported_match_count','order_or_extra_filter'])
queries['common_date_filter']='2016-12-11 to 2026-12-11';queries['endpoint']='OpenAlex works';queries['retrieved']='2026-12-11'
# Charts use only curated corpus, never search-engine hit totals.
colors={'Memory':'#22a699','Deliberation':'#4c78d0','Governance':'#9c6ac8','Human–AI teaming':'#e6a23c','Verification':'#e26968','Consciousness':'#8a98a8'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
years=list(range(2017,2027));trend=pd.crosstab(df.year,df.theme).reindex(years,fill_value=0).reindex(columns=colors,fill_value=0)
fig,ax=plt.subplots(figsize=(11,6),facecolor='#fbfcfe');trend.plot.bar(stacked=True,color=list(colors.values()),ax=ax,width=.75)
ax.set(title='The sampled frontier: memory, deliberation, and verification',xlabel='OpenAlex publication year',ylabel='Works retained in curated corpus');ax.legend(ncol=3,frameon=False,loc='upper left');ax.set_ylim(0,max(trend.sum(axis=1))+4);ax.tick_params(axis='x',rotation=0)
fig.text(.08,.015,f'n = {len(df)} selected works • 2016-12-11–2026-12-11 search window • NOT a field-wide growth estimate',fontsize=10,color='#546274');fig.tight_layout(rect=[0,.05,1,1]);fig.savefig(O/'trend.png',dpi=190);plt.close(fig)
# Co-authorship display: two representative authors per selected team, all actual edges among displayed authors.
display=[];theme_of={}
for _,r in groups.iterrows():
    sub=df[df.group==r['group']].sort_values('citations',ascending=False)
    a=sub.iloc[0].authors_observed.split(';')
    for name in [a[0],r.contact_author]:
        if name not in display:display.append(name);theme_of[name]=sub.iloc[0].theme
# Add cross-team author to make consortium linkage visible.
for name in ['Ryota Kanai','Deep Ganguli','Esin Durmus']:
    if name not in display:display.append(name);theme_of[name]='Consciousness' if name=='Ryota Kanai' else 'Governance'
fig=plt.figure(figsize=(13,15),facecolor='#fbfcfe');ax=fig.add_axes([.07,.39,.86,.51]);ax.set_aspect('equal');ax.axis('off')
ordered=sorted(display,key=lambda a:(list(colors).index(theme_of[a]),a));pos={a:np.array([np.cos(t),np.sin(t)]) for a,t in zip(ordered,np.linspace(0,2*np.pi,len(ordered),endpoint=False))}
for (a,b),w in co.items():
    if a in pos and b in pos:
        p,q=pos[a],pos[b];ax.plot([p[0],q[0]],[p[1],q[1]],color='#9aa8b9',alpha=.38,lw=.7+.6*min(w,3),zorder=1)
for a,p in pos.items():
    ax.scatter(*p,s=60+35*ac[a]['papers'],color=colors[theme_of[a]],edgecolor='white',zorder=3)
    q=p*1.09;ax.text(*q,a,ha='left' if p[0]>0 else 'right',va='center',fontsize=8.2)
ax.scatter(0,0,s=1000,marker='*',color='#172d48',zorder=4);ax.text(0,-.13,'Roger Keyserling\nHumanCodex AI Collective',ha='center',va='top',fontsize=10,fontweight='bold',color='#172d48')
for a in ['Michael S. Bernstein','Karthik Narasimhan','Yongfeng Zhang','Deep Ganguli','Lucy Lu Wang','Béla Gipp']:
    ax.plot([0,pos[a][0]],[0,pos[a][1]],color='#c39435',lw=1.3,ls=(0,(3,4)),alpha=.8,zorder=0)
ax.set_xlim(-1.7,1.7);ax.set_ylim(-1.3,1.3)
fig.text(.07,.97,'WHERE HUMANCODEX MEETS THE FIELD',fontsize=22,fontweight='bold',color='#172d48')
fig.text(.07,.94,'Co-authorship evidence, keyword structure, and your external position',fontsize=13,color='#536277')
fig.text(.07,.905,'A  |  Selected author network',fontweight='bold',fontsize=12,color='#172d48')
ax.legend(handles=[Line2D([0],[0],marker='o',lw=0,color=c,label=t) for t,c in colors.items()],loc='lower center',bbox_to_anchor=(.5,-.07),ncol=3,frameon=False,fontsize=10)
# Keyword graph: six shared method keywords plus six neighboring concepts. Edge weights are observed co-occurrences.
ax2=fig.add_axes([.08,.07,.84,.25]);ax2.axis('off');ax2.set_aspect('equal')
keys=[k for k,_ in kf.most_common(12)];kp={a:np.array([np.cos(t)*2.4,np.sin(t)]) for a,t in zip(keys,np.linspace(0,2*np.pi,len(keys),endpoint=False))}
for (a,b),w in kw.items():
    if a in kp and b in kp:
        p,q=kp[a],kp[b];ax2.plot([p[0],q[0]],[p[1],q[1]],lw=.6+w*.65,color='#7f96ac',alpha=.45)
for a,p in kp.items():
    ax2.scatter(*p,s=70+40*kf[a],color='#22a699',edgecolor='white',zorder=3);ax2.text(*(p*1.13),a,ha='center',va='center',fontsize=9)
ax2.set_xlim(-3.6,3.6);ax2.set_ylim(-1.5,1.5)
fig.text(.07,.345,'B  |  Keyword co-occurrence in the retained works',fontweight='bold',fontsize=12,color='#172d48')
fig.text(.07,.035,'Solid lines: observed co-authorship / keyword co-occurrence. Dashed gold: interpreted thematic links, NOT collaboration.\nNode size: sampled papers / keyword frequency. Six colors: expert-coded questions and methods, not discovered communities.\nOpenAlex snapshot 11 Dec 2026 • selected corpus, not a comprehensive census • author lists truncated for two works.',fontsize=9,color='#536277',linespacing=1.6)
fig.savefig(O/'research_network.png',dpi=190,facecolor=fig.get_facecolor());plt.close(fig)
co_df=pd.DataFrame([{'author_1':a,'author_2':b,'shared_selected_works':w} for (a,b),w in co.items()]).sort_values('shared_selected_works',ascending=False)
kw_df=pd.DataFrame([{'keyword_1':a,'keyword_2':b,'shared_selected_works':w} for (a,b),w in kw.items()]).sort_values('shared_selected_works',ascending=False)
notes=pd.DataFrame({'method_note':[
'Rapid purposive landscape, not a systematic review or field-wide bibliometric ranking.',
'All metrics use only the 30-work curated corpus; recent means publication years 2024–2026 through 11 December.',
'Group rank: recent retained paper count descending, then citations to those recent papers, then all retained citations.',
'Author rank: recent retained paper count descending, then all retained citations. Full counting; no field/age normalization; self-citations included.',
'Institution proxy uses one selected last-known affiliation of each team anchor, not work-level affiliation. Ambiguous anchors excluded from institution ranks.',
'Formal lab membership was not verified. Groups are manually labeled coauthor/project teams, not institutional output totals.',
'Co-authorship edges use all authors supplied by OpenAlex, normalized only for formatting and the Shunyu Yao name. Two lists capped at 20 authors; networks are incomplete.',
'Keyword edges use three selected verbatim OpenAlex keywords per paper; no synonym expansion. Theme assignment is expert coding, not unsupervised community detection.',
'HumanCodex external node is sourced from PDF copyright Roger Keyserling and HumanCodex AI Collective; no OpenAlex author/paper match found.',
'Newest preprints are selected indexed hits, not a comprehensive newest-preprint list; metadata-only, no claim of demonstrated findings.',
'30-work trend excludes separate newest-preprint watchlist additions not already in corpus. Dates are OpenAlex publication dates, sometimes proceedings dates.',
'No 2016–2021 works retained after relevance selection; this is not evidence that those years had no relevant research.',
'All citations are OpenAlex snapshot values, not publisher citation counters; multiple editions may split citations.',
'Whitepaper performance figures have no benchmark protocol, denominators, uncertainty intervals, or traceable evaluation supplied in the six-page PDF.'
]})
with pd.ExcelWriter(O/'ranked_research_landscape.xlsx',engine='openpyxl') as w:
    for name,data in [('Ranked groups',groups),('Author ranks',auth),('Institution proxies',instit),('Selected works',df),('Newest preprints',preprints),('Queries',queries),('Trend counts',trend.reset_index()),('Coauthor edges',co_df),('Keyword edges',kw_df),('Read me',notes)]:
        data.to_excel(w,sheet_name=name,index=False)
        ws=w.sheets[name];ws.freeze_panes='B2';ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:cell.fill=PatternFill('solid',fgColor='17324D');cell.font=Font(name='Arial',bold=True,color='FFFFFF');cell.alignment=Alignment(wrap_text=True,vertical='top')
        ws.row_dimensions[1].height=32
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.font=Font(name='Arial',size=10);cell.alignment=Alignment(vertical='top',wrap_text=True)
                if cell.row%2==0:cell.fill=PatternFill('solid',fgColor='F1F5F9')
                if isinstance(cell.value,str) and cell.value.startswith('https://'):cell.hyperlink=cell.value;cell.font=Font(name='Arial',size=10,color='1872A2',underline='single')
        for col in ws.columns:
            width=min(68,max(14,max(len(str(c.value or '')) for c in list(col)[:80])*.65));ws.column_dimensions[col[0].column_letter].width=width
        for i in range(2,ws.max_row+1):ws.row_dimensions[i].height=44 if name not in ['Coauthor edges','Keyword edges','Author ranks'] else 28
print('WORKS',len(df),'GROUPS',len(groups),'AUTHORS',len(auth));print(groups[['sample_rank','group','papers_2024_2026','corpus_citations']].to_string(index=False));print(trend.to_string())
