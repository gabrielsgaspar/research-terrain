# Paper 1: is the reversal known, and what else could explain it? Literature scan, 2026-12-07

Written by a worker of the planner run (decided by the planner under
Gabriel's delegation of 2026-12-03, extended 2026-12-05). Searched on
2026-12-07 with web search (academic and official hosts), the Consensus
paper index (Semantic Scholar, OpenAlex) and the authors' own PDFs. The
search is wide but not exhaustive: SSRN and NBER were searched through
the web index only, and Portuguese-language theses outside SciELO were not
searched one by one. "Read" means the PDF text was read; "abstract" means
only the abstract or a summary page was read; numbers from abstracts are
marked "(abstract)".

Our result, for reference (exploration half only, nothing is a finding):
the mayor's party incumbency effect in close races moved from -0.0726
(2008-2016 cohorts) to +0.143 (2020 cohort, outcome 2024), swing 0.216
(SE 0.0425), `research/explore-runs/0012/45252259366.md`. Per cohort
(outcome four years later): 2004 -0.00564, 2008 -0.0701, 2012 -0.123,
2016 -0.0192, 2020 0.143 (same record, S1).

## 1. Is the 2020 reversal already documented?

**Verdict: not in any source found.** No paper or working paper estimates
the party (or personal) incumbency effect of Brazilian mayors for the 2020
cohort re-running in 2024 with a close-race design. The record re-election
rate of 2024 is widely reported (81-82% of mayors who ran; CNM, as
reported in the press and in Casais and Wang 2025), and two 2025 studies
relate amendment money to 2024 re-election by regression on all races,
not by close races. The one close-race study of 2020 (Ballester Molina
and Mazza 2023) covers the 2016 cohort (outcome 2020) and finds no
significant effect, which matches our 2016 cohort (-0.0192).

The closest theory is Schiumerini (2025): incumbency bias follows the gap
between what voters expect and what an office can deliver, and Brazilian
mayors had an advantage only when large transfers flowed in the
commodity boom of the 2000s. That predicts a reversal whenever local
money surges; it has not been applied to 2020-2024.

## 2. Sources

| # | Source | Question and data | Close-race RD? | What they find | Bears on our reversal | Predicts the start with the 2016 cohort? |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Klašnja and Titiunik (2017), "The Incumbency Curse: Weak Parties, Term Limits, and Unfulfilled Accountability", *APSR* 111(1), 129-148, https://doi.org/10.1017/S0003055416000575 (abstract; numbers in `research/ideas/0012-incumbency-curse.md`) | Party incumbency, Brazilian mayors, elections 1996-2012 | Yes | Large losses for the party that narrowly wins (-0.15); explained by term limits plus weak parties | The benchmark; our like-for-like -0.163 | No: ends with the 2008 cohort |
| 2 | de Magalhães (2015), "Incumbency Effects in a Comparative Perspective: Evidence from Brazilian Mayoral Elections", *Political Analysis* (2015); working paper Bristol CMPO 12/284, https://ideas.repec.org/p/bri/cmpowp/12-284.html (abstract) | Personal incumbency, unconditional on re-running, 1996-2008 | Yes | No effect for the 1996 cohort; mostly none for 2000; a **strong advantage for the 2004 cohort in 2008** (abstract) | The curse already varied by cohort before 2016: the 2004 cohort (term 2005-2008, a revenue boom) had none. Our 2004 cohort is also near zero (-0.00564) | No, but it shows cohort swings are not new |
| 3 | Araújo et al. (2020), "A vantagem do incumbente nas eleições municipais e estaduais brasileiras: um estudo de 2000 a 2018", *Revista do Serviço Público* (abstract) | Mayors and governors, repeated candidate pairs, 2000-2016 | No (repeated pairs) | Mayors' disadvantage 2.7 points on average; it fell from 2000 to 2008 and grew in 2012 and 2016 | Same shape as our 2008 and 2012 cohorts (outcomes 2012 and 2016) | No: ends in 2016 |
| 4 | De Magalhães, Gemignani and Hirvonen (2025), "Political Careers in Brazil: the effect of winning vs. being the runner-up", Bristol DP 25/803, SSRN 5106416, https://www.bristol.ac.uk/efm/media/workingpapers/working_papers/pdffiles/dp25803.pdf (read, first pages) | All offices, 1998-2014 | Yes | Becoming mayor gives no incumbency advantage | Pre-2016 baseline | No |
| 5 | Ballester Molina and Mazza (2023), "Covid-19 & the 2020 Brazilian Municipal Elections", undergraduate thesis, Universidad de San Andrés, https://dspaceapi.live.udesa.edu.ar/server/api/core/bitstreams/fb70de91-3834-41a4-887b-a2d6d4c2405b/content (read) | Personal incumbency, 2016 cohort, outcome 2020; interaction with Covid cases and deaths | Yes | A slight, non-significant disadvantage; no interaction with Covid cases or deaths | The pandemic election did not help the 2016 winners much; matches our 2016 cohort | Says the pandemic did not start it |
| 6 | Chauvin and Tricaud, "Gender and Electoral Incentives: Evidence from Crisis Response", NBER WP 32410, https://www.nber.org/system/files/working_papers/w32410/w32410.pdf (abstract) | Covid policy of female and male mayors, 2020 | Yes (gender) | Differences only among mayors eligible to re-run | Mayors facing the 2020 vote behaved strategically in the pandemic; no incumbency estimate | No |
| 7 | Leal et al. (2025), "Emendas parlamentares destinadas ao Sistema Único de Saúde e a reeleição de prefeitos municipais do Brasil em 2024", *Cadernos de Saúde Pública*, https://www.scielo.br/j/csp/a/HQTzyt6zxq4RTcMffZY4GQP/?lang=en (abstract) | Health amendments per head 2021-2024 and re-election in 2024, 2,818 towns, mayors who ran | No (hierarchical logit) | Positive, significant association | An amendment link by association only; conditions on running (selection) | No |
| 8 | Casais and Wang (2025), "Emendas reelegem um prefeito?", Insper policy paper, https://www.centraldasemendas.info/central-aprendizagem/post/insper---emendas-reelegem-um-prefeito-licSGpCL1supfjJ (read, methods and results) | Amendments and re-election, 2016, 2020, 2024 | No (logit and linear) | No direct effect of amendments on re-election; signs that towns with more amendments have fewer candidates; preliminary | The money link is weak there too; points to less competition | No |
| 9 | Avis, Ferraz, Finan and Varjão (2022), "Money and Politics: The Effects of Campaign Spending Limits on Political Entry and Competition", *AEJ: Applied* 14(4), 167-199; NBER WP 23508, https://www.nber.org/system/files/working_papers/w23508/w23508.pdf (read in idea 0012) | Spending caps of 2016 (Lei 13.165/2015), kink design | No (kink) | Stricter caps bring more, less wealthy candidates and fewer re-elections | Caps began with the 2016 election (outcome of the most cursed cohort, 2012) and kept their real value to 2024: they cannot produce a 2016-to-2020 cohort change | No |
| 10 | Wachsmann (2026), "Democracy on a Budget", FGV EESP working paper, November 2026, https://michel.wachsmann.com.br/samples/Democracy_on_a_Budget.pdf (read, abstract and introduction) | The 2015 corporate-donation ban (ADI 4650) and party recruitment, local parties, 2012 vs 2016 | No (difference in differences) | Exposed local parties recruited 15.1% fewer members (of the 2012 mean) | The ban weakened some parties' candidate pools from 2016; no incumbency estimate | Hits the 2012 cohort's outcome first; timing points away |
| 11 | Brollo, Nannicini, Perotti and Tabellini (2013), "The Political Resource Curse", *AER* 103(5), 1759-1796, https://doi.org/10.1257/aer.103.5.1759 (abstract; NBER WP 15705) | FPM transfers at population thresholds | RD on population, not on races | More transfers: more corruption, weaker challengers, and a higher re-election chance for the incumbent (about 4 points, about 7%, in the working-paper versions; unverified in the AER table) | Formula money helps incumbents | Fits a fiscal-cycle rival (section 3) |
| 12 | Litschig and Morrison (2013), "The Impact of Intergovernmental Transfers on Education Outcomes and Poverty Reduction", *AEJ: Applied* 5(4), 206-240, https://doi.org/10.1257/app.5.4.206 (abstract) | FPM thresholds, 1982-1985 | RD on population | About 20% more local spending per head; incumbent party re-election about 10 points higher in 1988 ("somewhat noisier", abstract) | Same | Same |
| 13 | Monteiro and Ferraz (2010 draft), "Does Oil Make Leaders Unaccountable?", USP TD-E15/2011, https://j4.fearp.usp.br/images/pesquisa/Anexos/Publicacoes/Textos_discussao/REC/2011/TD-E15-2011.pdf (abstract and summary) | Offshore oil royalties, Brazilian mayors, 2000-2008 | No (geographic royalty rule) | One SD more royalties raised re-election by 16 points in 2000; the effect faded by 2008 | Windfalls help incumbents, at least at first | Same |
| 14 | Schiumerini (2025), *Incumbency Bias: Why Political Office is a Blessing and a Curse in Latin America*, Cambridge University Press, ISBN 9781009636490, https://www.cambridge.org/core/product/identifier/9781009636490/type/book; interview https://democracyparadox.com/2025/12/10/luis-schiumerini-on-incumbency-bias/ (interview read) | Brazil, Argentina, Chile | Uses RD among other designs (book not read) | Incumbency is a curse where offices are expected to deliver much but lack money and discretion; Brazilian mayors had an advantage only in the commodity boom, when transfers flowed | The closest theory: a revenue surge should lift the curse | Yes if 2017-2020 brought more money than 2013-2016 |
| 15 | Passos (2019), "Maiores transferências federais aumentam a probabilidade de reeleição?", *Revista de Desenvolvimento e Políticas Públicas* (abstract) | FPM thresholds, elections 2004-2016 | RD on population | More federal transfers raise mayors' re-election, more in small towns | Same | Same |
| 16 | "Contextos competitivos fazem diferença? O efeito do fim das coligações proporcionais sobre a fragmentação partidária (2016-2020)", *E-Legis* 16(40), https://doi.org/10.51206/elegis.v16i40.839 (abstract); and *Caderno CRH* 37 (2024), https://www.scielo.br/j/ccrh/a/B88kKgVyZST9BCxSGW4qnnC/ (abstract) | End of council coalitions (EC 97/2017), 2016 vs 2020; 2022 | No | Fewer effective parties in councils, more where parties had been allied; small parties lost | The coalition ban reshaped local party systems at the 2020 and 2024 elections alike | It hits the 2016 cohort's outcome (2020) first, so it could start the change |
| 17 | Avelino Filho, Biderman and Desposato (2022), "Sources of the Incumbency (Dis)Advantage", *BPSR* 16(1) (abstract) | Federal and state deputies, open-list PR | Yes (vote thresholds) | A positive incumbency advantage for legislators, largest in poor areas | The legislators who control amendments are themselves advantaged | No |
| 18 | Press and NGO counts, 2024 (Câmara news: https://www.camara.leg.br/noticias/1099005-tse-divulga-numero-de-candidatos-nas-eleicoes-municipais-2024; Congresso em Foco on Inesc) | Candidate registrations | No | Mayoral candidates 18,416 (2020) to 15,573 (2024); 3.4 to 2.7 per town; more single-candidate races; registered parties 35 (2016) to 29 (2024) | Party consolidation and less competition at the 2020 cohort's re-run | Mostly 2024 only |

No study was found on the public campaign fund (FEFC, 2018 on) and
mayoral incumbency, or on pandemic emergency aid (auxílio emergencial) and
mayors' re-election with a credible design (one working paper on
ResearchGate, "Reeleição de Prefeitos e o Enfrentamento à Pandemia de
Covid-19 em 2020", reports mixed results; not read).

## 3. Candidate explanations from the literature, and what timing says

Cohorts and their terms (the outcome election is four years after the
cohort's election):

| Cohort | Term | Our jump | What changed for that cohort's term or re-run |
| --- | --- | --- | --- |
| 2004 | 2005-2008 | -0.00564 | commodity and revenue boom |
| 2008 | 2009-2012 | -0.0701 | 2009 transfer dip, then growth |
| 2012 | 2013-2016 | -0.123 | deep recession 2015-2016; first election with the donation ban, spending caps and a 45-day campaign (2016) |
| 2016 | 2017-2020 | -0.0192 | mandatory individual amendments (EC 86/2015); slow recovery; pandemic election with federal aid (2020); coalition ban and FEFC first used (2020) |
| 2020 | 2021-2024 | 0.143 | Pix transfers and RP9; strong revenue growth 2021-2022; a larger FEFC; party mergers and federations; fewer candidates (2024) |

| Explanation | Who proposes it | Design | Starts with the 2016 cohort? | Comment |
| --- | --- | --- | --- | --- |
| Budget power of deputies (amendments, Pix, RP9) | Leal et al. 2025; Casais and Wang 2025; press | Association, no RD | Yes (mandatory amendments from 2016) | Our tests found no link at power (campaigns 0014 S4-S5, 0016, 0032, 0033) |
| Municipal fiscal cycle (formula transfers, royalties) | Schiumerini 2025 (theory); Brollo et al. 2013, Litschig and Morrison 2013, Passos 2019, Monteiro and Ferraz 2010 (effects of transfers) | RD on population thresholds; no study of cohort variation | Yes, mildly (recovery 2017-2020 after the 2013-2016 recession) | Fits the cohort pattern loosely; the 2021-2024 term had about 0.34 log points of real growth in formula money against 0.03-0.09 before, but within a cohort towns differ by only 0.06, so close races cannot test it at power (idea 0037) |
| Pandemic and emergency aid | Ballester Molina and Mazza 2023 (null) | RD | It acts on the 2016 cohort only | The 2020 cohort re-ran in 2024, with no pandemic |
| Corporate-donation ban, spending caps, shorter campaigns (2015 reform) | Avis et al. 2022; Wachsmann 2026 | Kink; DiD | No: first used for the 2012 cohort, the most cursed | Caps kept their real value to 2024 |
| End of council coalitions (EC 97/2017) | E-Legis; Caderno CRH | Descriptive | Yes (first used 2020) | Acts on the 2016 and 2020 cohorts alike; the 2020-minus-2016 contrast (0.162) nets it out |
| Party consolidation 2022-2024 (performance threshold, mergers, federations) and fewer candidates | Press; Casais and Wang 2025 (fewer candidates) | Descriptive | No (2024 only) | Also a coding question: 1,299 rows of 2020 inside h are in a party that became a 2024 federation (`research/explore-runs/0012/45252259366.md`) |
| Public campaign fund (FEFC) | None found | - | Yes (first municipal use 2020) | W1: fails R-POWER (`research/ideas/0012-incumbency-curse.md`) |

The rivals, their tests, power and ranking are in
`research/ideas/0037-fiscal-cycle-curse.md`, section "Rivals ranked".
In short: no rival is testable at power on the exploration half; the
fiscal cycle is the most valuable and the newest, and fails R-POWER by a
factor of 3.4.

For the paper: name the 2020-term fiscal boom (formula money up about 40%
in real terms, idea 0037) as a rival it cannot rule out, and put the
federation coding check in idea 0012's registration robustness list (PR
#836, Gabriel's).
