# Replicating the within-work ranking of exceptional sentences

**Finding.** The frozen pair-trained model again put an editorial 7 above a 5 or 6 more often than the released scorer on the primary reading. Its work-averaged accuracy was **73.1%**, against **63.3%** for the released scorer and **50.0%** for always giving 6. The lead over the released scorer was smaller than in the original study, and its 95% interval still included zero. Keep the released model as the written benchmark. The clearest advantage in the fresh regulated rhapsodies was in separating a 7 from a 5. In those works both readers gave the released scorer a small edge on 7 versus 6.

## What happened on the fresh works?

The primary blind AI editor gave twelve sentences a 7 across eleven works. Together with 49 distinct same-work sentences graded 5 or 6, they supplied 52 eligible comparisons. The pair-trained model won 38 of 52 and the released model won 34 of 52. The reported percentages give each informative work equal weight. For example, two wins in a work with two eligible pairs count as much as six wins in a work with six. Always giving 6 ties every pair and earns half credit.

| Reader and comparison | Informative works | Eligible pairs | Frozen pair-trained | Released score | Always 6 |
|---|---:|---:|---:|---:|---:|
| Primary, 7 versus 5 or 6 | 11 | 52 | **73.1%** | 63.3% | 50.0% |
| Primary, 7 versus 5 | 10 | 28 | 91.5% | 78.3% | 50.0% |
| Primary, 7 versus 6 | 11 | 24 | 65.9% | 53.8% | 50.0% |
| Primary, regulated 賦, 7 versus 5 or 6 | 7 | 40 | 74.4% | 63.7% | 50.0% |
| Primary, discursive prose, 7 versus 5 or 6 | 4 | 12 | 70.8% | 62.5% | 50.0% |
| Second, 7 versus 5 or 6 | 12 | 53 | **71.6%** | 66.3% | 50.0% |
| Second, 7 versus 5 | 12 | 30 | 76.8% | 72.2% | 50.0% |
| Second, 7 versus 6 | 10 | 23 | 65.2% | 66.3% | 50.0% |
| Second, regulated 賦, 7 versus 5 or 6 | 7 | 40 | 72.7% | 63.6% | 50.0% |
| Second, discursive prose, 7 versus 5 or 6 | 5 | 13 | 70.0% | 70.0% | 50.0% |

**7 versus 6 in 骈文.** On the primary reading of the rhapsodies, the pair-trained model scored **60.7%** against **63.1%** for the released scorer (18 pairs across seven works). On the second reading it scored **64.5%** against **66.2%** (19 pairs, seven works). On 7 versus 5 in the same genre the corresponding comparisons were **91.4% versus 69.0%** and **84.0% versus 66.7%**. Both readers picked the same seven exceptional sentences in the rhapsodies. Their choices for which surrounding lines merited a 5 or 6 affected the comparisons. Across genres the models each won 14/24 primary 7-versus-6 pairs and 15/23 secondary ones. The work-averaged percentages differ because those wins came in different works.

**Uncertainty and controls.** The primary advantage over the released scorer was **+9.8 percentage points** (paired 95% work-bootstrap interval **−11.8 to +31.0**), and over the constant **+23.1 points** (**+4.3 to +38.1**). The candidate beat the released scorer in six informative works and fell behind in five. Keeping the chronological matches intact during resampling gave intervals of −6.2 to +26.1 and +8.2 to +37.8 points, respectively. Under 999 within-work grade shuffles, the candidate averaged 50.3% (one-sided permutation p = 0.010). This tests whether the ordering carries information about the location of the editors’ 7s within works.

The second AI editor chose twelve 7s across twelve works. The editors agreed exactly on 202/256 grades and were within one point on all 256, with eleven shared 7s. The secondary lead over the released scorer was +5.3 points (95% interval −16.6 to +26.7), and over the constant +21.6 (+3.5 to +37.1). The shuffled candidate averaged 50.4% (p = 0.014). All 10,000 genre-stratified resamples contained eligible primary and secondary combined comparisons. The other 21 works on the primary reading supplied no eligible pair. Every one of their sampled sentences still received a blind judgment.

**Replication decision.** The fresh results satisfy the required coverage of two informative works in each genre and support an advantage over always giving 6 under both readings. The lower bound against the released scorer fell below zero. The original primary figures were 69.0% versus 43.6% (38 pairs, seven works), a lead of 25.5 points. The smaller fresh lead and the performance on the close 7-versus-6 distinction in 骈文 give no basis for replacing the current model. Independent human judgments and a conversion from relative ranks to absolute grades remain open.

## A line both editors graded 7

In 鄭絪’s 《初日照露盤賦》, both editors selected **「日華映兮光複臨，露彩揚兮色彌深。」** The primary editor singled out the matched placement of 兮 and the echo of 臨 and 深. Compare it with two lines in the same work that both editors graded 6. [Pinned text](https://zh.wikisource.org/w/index.php?oldid=1981388)

| Sentence | Editorial grade | Pair-trained ordering value | Released grade estimate |
|---|---:|---:|---:|
| 凝素彩而泛灩，鮮顥氣之絪縕。 | 6 | 0.122 | 6.155 |
| 日華映兮光複臨，露彩揚兮色彌深。 | 7 | 0.513 | 6.089 |
| 承露華以逾明，焜霽色而共曉。 | 6 | 0.521 | 5.940 |

The pair-trained model orders the first comparison correctly and narrowly misses the second. The released scorer does the reverse. Both models thus see part of the distinction in a work where the two editors agree. The first numeric column is on a relative scale and has no interpretation as a 1–7 grade.

## How the replication works

This study asks whether two frozen models can order a 7 above a 5 or 6 from the same work for written musical beauty (音律美). The candidate learned from 4,232 pairs in seven *earlier* training works. The comparator is the released text model's unrounded score. Giving every sentence 6 ties every comparison and earns half credit. We count correct orderings inside each informative work and then average over works equally. The replication contributes a new cohort to a question set by an earlier 16-work experiment. Only the fresh cohort enters the decision. [Original study](within-work-rank.md) · [Prospective design](../research/within-work-replication.md)

The two archived coefficient sets, feature order, historical lexicons and training means and scales were loaded directly. All 128 original target forecasts were reproduced with a maximum absolute difference of **zero** for all three methods. The new predictions used the 899 sentences in their original paragraphs. We sealed the forecasts before opening the anonymous reading packet. Each of two separate AI editorial sessions saw all 256 targets, with up to two context sentences on each side within the same paragraph. They used the same written 1–7 rubric and gave an exact target quote and a reason for each grade. A 7 meant exceptional and worth memorizing. The two readings are judgments on the same cohort. First-read ease (顺口) and listening 音律美 have separate human validation tasks.

## Sources and independence

Sixteen Tang regulated rhapsodies (律賦) represent parallel prose (骈文). Each is matched to a separate discursive prose work by documented period of author activity. All 32 credited authors are distinct. Nine pairs fall in the stratum from 肅宗 to 憲宗 and seven in the stratum from 穆宗 to 宣宗. The matching evidence dates authors’ activity and allows uncertainty about the particular work’s composition. Eight intact target sentences per work were selected at spaced positions independently of scores. The archive records 231 candidate records, 200 volume catalogues and all witness revisions. Novelty here refers to the research project’s training and evaluation archive. The AI editors’ pretraining exposure is unknown. [Source selection](../src/within_work_replication_sources.py)

| Pair | Regulated 賦 and dating evidence | Discursive prose and dating evidence |
|---|---|---|
| 1 | 張友正 [《八使出巡賦》](https://zh.wikisource.org/w/index.php?oldid=497497) · 貞元 | 崔龜從 [《請降九宮壇為中祠議》](https://zh.wikisource.org/w/index.php?oldid=1978343) · 元和 |
| 2 | 周存 [《觀太學射堂賦》](https://zh.wikisource.org/w/index.php?oldid=1980852) · 德宗時 | 崔廈 [《駁追諡隴右節度使郭知運議》](https://zh.wikisource.org/w/index.php?oldid=1973382) · 乾元 |
| 3 | 張濛 [《服蒼玉賦》](https://zh.wikisource.org/w/index.php?oldid=8618035) · 德宗朝 | 王彥威 [《論憲宗葬議》](https://zh.wikisource.org/w/index.php?oldid=1975950) · 元和 |
| 4 | 鄭絪 [《初日照露盤賦》](https://zh.wikisource.org/w/index.php?oldid=1981388) · 大和 | 裴通 [《金庭觀晉右軍書樓墨池記》](https://zh.wikisource.org/w/index.php?oldid=1981343) · 穆宗朝 |
| 5 | 林滋 [《文戰賦》](https://zh.wikisource.org/w/index.php?oldid=1972968) · 會昌 | 鄭遂 [《東都神主議》](https://zh.wikisource.org/w/index.php?oldid=8377968) · 會昌 |
| 6 | 陸瑰 [《曲水杯賦》](https://zh.wikisource.org/w/index.php?oldid=1980726) · 開成 | 史重厚 [《重建司空溧陽侯廟記》](https://zh.wikisource.org/w/index.php?oldid=1973280) · 會昌 |
| 7 | 韋琮 [《月明星稀賦》](https://zh.wikisource.org/w/index.php?oldid=1973415) · 武宗朝 | 韋煥 [《新修湖山廟記》](https://zh.wikisource.org/w/index.php?oldid=1974046) · 大中三年 |
| 8 | 李君房 [《清濟貫濁河賦》](https://zh.wikisource.org/w/index.php?oldid=8733510) · 貞元 | 王師簡 [《下泊宮三茅君素像記》](https://zh.wikisource.org/w/index.php?oldid=1981238) · 元和 |
| 9 | 李子卿 [《興唐寺聖容瑞光賦》](https://zh.wikisource.org/w/index.php?oldid=1972865) · 大曆 | 鄭宗經 [《德陽龜勝山道場記》](https://zh.wikisource.org/w/index.php?oldid=1979682) · 元和 |
| 10 | 高孚 [《白雲起封中賦》](https://zh.wikisource.org/w/index.php?oldid=1980788) · 文宗時 | 溫璠 [《淨觀聖母記》](https://zh.wikisource.org/w/index.php?oldid=8401626) · 大中九年 |
| 11 | 獨孤鉉 [《聚米為山賦》](https://zh.wikisource.org/w/index.php?oldid=1975632) · 元和 | 歸融 [《順宗加諡至德宏道大聖大安孝皇帝議》](https://zh.wikisource.org/w/index.php?oldid=1973818) · 元和 |
| 12 | 趙蕃 [《月中桂樹賦》](https://zh.wikisource.org/w/index.php?oldid=8735960) · 元和 | 蘇端 [《駁司徒楊綰諡議》](https://zh.wikisource.org/w/index.php?oldid=1972878) · 肅宗朝 |
| 13 | 楊宏真 [《一鶚賦》](https://zh.wikisource.org/w/index.php?oldid=1975973) · 元和 | 李嶸 [《獻懿二祖宜藏夾室議》](https://zh.wikisource.org/w/index.php?oldid=7904479) · 德宗朝 |
| 14 | 侯冽 [《性猶湍水賦》](https://zh.wikisource.org/w/index.php?oldid=1980175) · 元和 | 孟簡 [《建南鎮碣記》](https://zh.wikisource.org/w/index.php?oldid=1979555) · 元和 |
| 15 | 李遠 [《蟬蛻賦》](https://zh.wikisource.org/w/index.php?oldid=1975100) · 開成末 / 宣宗朝 | 楊漢公 [《干祿字書後記》](https://zh.wikisource.org/w/index.php?oldid=2095108) · 大和 |
| 16 | 楊發 [《太陽合朔不虧賦》](https://zh.wikisource.org/w/index.php?oldid=1971380) · 大和 | 盧恕 [《楚州新修吳太宰伍相神廟記》](https://zh.wikisource.org/w/index.php?oldid=1974471) · 大中時 |

**Dating qualification.** The anthology headnote for 李遠 says 會昌九年, although the 會昌 era ended in its sixth year. His own 《靈棋經序》 describes a journey late in 開成, and the 《資治通鑑》 records his appointment to Hangzhou under 宣宗. Both place 李遠 in the matching stratum. The composition year of 《蟬蛻賦》 remains uncertain. [Anthology headnote](https://zh.wikisource.org/w/index.php?oldid=8371739) · [李遠’s preface](https://zh.wikisource.org/w/index.php?oldid=1973341) · [《資治通鑑》卷二四九](https://zh.wikisource.org/w/index.php?oldid=2113498)

The catalogue also calls 韋琮 a chancellor under 武宗. The 《舊唐書》 dates his appointment to 大中元年 under 宣宗, in the same broad stratum used in this test. Two errors matter more for matching. 崔龜從’s source notice cites his 元和 examination. His 九宮 memorial is dated 太和三年 (829), in the later stratum. 歸融 also passed the examinations in 元和, but the 《唐會要》 names him as author of the posthumous-title proposal for a rite in 大中三年. An additional analysis omits those two full period pairs. A stricter version also omits the pairs containing 王彥威’s memorial on 憲宗’s funeral and 裴通’s narrative of a 元和 visit. Two additional memorials have independent dates that support their assigned stratum. The 《通典》 places 崔廈’s objection in 永泰 and 蘇端’s in 大曆十三年 (778). These exclusions were recorded before either set of ratings was joined to the forecasts. [韋琮’s appointment](https://zh.wikisource.org/w/index.php?oldid=2693010) · [崔龜從’s biography and memorial](https://zh.wikisource.org/w/index.php?oldid=1744872) · [Dating the 九宮 memorial](https://zh.wikisource.org/w/index.php?oldid=788797) · [《通典》卷一〇四](https://zh.wikisource.org/w/index.php?oldid=1997020) · [歸融’s authorship and date](https://zh.wikisource.org/w/index.php?oldid=2274653)

**Did the date qualifications affect the answer?** Removing the two matches with documented cross-period memorials left the primary 52 and secondary 53 comparisons intact. None of those four works supplied an eligible pair. Removing all four date-sensitive matches left 44 primary comparisons in nine informative works. The candidate scored 70.8%, the released model 62.5% and the constant 50.0%. The paired 95% interval for the lead over the released model was −15.6 to +31.9 points. On the second reading of this stricter subset the respective figures were 69.2%, 66.2% and 50.0% (45 comparisons, ten works). Both checks yield the same decision as the full cohort. [Dating sensitivity procedure](../hpc/within-work-replication-dates.py)

**Source replay.** A separate source-only job repeated the selection with a corrected parser that distinguishes short unlinked work headings from personal names. It reproduced all 32 works, source revisions, sentence contexts, targets, blind IDs and the anonymous packet exactly. Both screens reserved 614 prior author names, 2,164 titles, 1,439 edition revisions and 5,704 long text spans. The corrected parser and original screen are preserved separately in the archive.

## Gilbreth record

The archive is `$SHUNKOU_ROOT/results/rank-replication-u1tb9xkg`. The new forecast SHA-256 is `59adc8a64f14f5e7b327803039b1ab93b4b886f8cd88e8fd1d0dd796f72f156d`. Jobs `12638012` and `12638611` selected the material and produced the frozen predictions. Job `12638650` verified the source replay. Job `12638749` joined the original submissions and evaluated both readings on a Gilbreth GPU. Job `12638750` independently verified the source revisions, every eligible ordering, training provenance and grade quotations. Job `12638751` ran the additional dating analysis. The corpus, per-sentence ratings, model files and numerical outputs remain on Gilbreth. [Reproduction instructions](../hpc/README.md#frozen-within-work-ranking-replication)
