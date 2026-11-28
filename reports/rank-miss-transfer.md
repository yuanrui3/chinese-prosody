# Why did the frozen ranker miss a 7?

**Decision.** Keep the released scorer as the written benchmark. Neither repair gained a single fresh 7-versus-6 ordering. On the primary blind reading of the rhapsodies, the frozen model and both repairs scored **34.2%**, the released scorer **45.6%**, and always giving 6 **50.0%**. This cohort also identifies two limitations of the test itself: the training archive contains no examples of matched medial 兮, and the fresh rhapsodies yield no ranking on which the semicolon correction disagrees with the frozen model.

## What the earlier editors heard in the writing

In the preceding cohort of 16 Tang regulated rhapsodies (律賦), the frozen pair-trained model reversed eight of the primary AI editor's eighteen same-work 7-versus-6 pairs and seven of the second editor's nineteen. Seven reversals were shared. All eight distinct reversals arose from just five sentences graded 7. Giving a model credit for three repairs to the same sentence can exaggerate how widely it improves. The audit reproduces the model's exact ordering and lists the Chinese on both sides of every miss. [Eight comparisons and all sixteen feature contributions](rank-miss-audit.md)

Three examples distinguish the model's arithmetic from the editors' literary judgments.

- Both editors prized the compressed movement in **雙眸電擊，六翮雲浮。** The eyes strike in an instant and the wings hang aloft. The model preferred three longer alternatives on the primary reading. Its learned reward for character count was the largest disadvantage in all three comparisons. The two editors' reactions support a hypothesis about expressive compression. They do not establish the effect of character count in a listener. [楊宏真《一鶚賦》](https://zh.wikisource.org/w/index.php?oldid=1975973)
- Both editors drew attention to the returning 兮 in **日華映兮光複臨，露彩揚兮色彌深。** In the near tie against **承露華以逾明，焜霽色而共曉。**, the neighboring grammatical patterns and the opposition of clause-ending tones favored the 6. Once all sixteen contributions were summed, its advantage was only 0.0085 on the ranker's relative scale. A second 7 with corresponding medial 兮, **離離兮弄影如晦，皎皎兮澄明不流。**, also lost to a 6. [鄭絪《初日照露盤賦》](https://zh.wikisource.org/w/index.php?oldid=1981388) · [韋琮《月明星稀賦》](https://zh.wikisource.org/w/index.php?oldid=1973415)
- In **波旬下，回祿升，爍寶刹，炘金繩；忽星透而泉噴，遂煙消而氣澄。**, the semicolon comes after four triplets. Two six-character clauses follow it, giving twelve characters on each side. The model compares the first three clauses with the last three. This single feature cost the passage 1.021 units against **泛兮墊溺之濟巨川，煥乎重昏之照初旭。** The complete model margin was −0.575. Both editors' rationales singled out the shift of pace. [李子卿《興唐寺聖容瑞光賦》](https://zh.wikisource.org/w/index.php?oldid=1972865)

## What was tested on fresh works

The primary repair detected 兮 repeated at the same interior position in two adjacent, equally long clauses. It allowed one new weight while freezing the original model. **None of the 337 original training sentences contained that pattern**, so none of their 4,232 training pairs could teach it a weight. The fitted weight was exactly zero. It left every earlier error and every fresh forecast unchanged. On the fresh set it detected three sentences in 喬潭's 《素絲賦》, including **當軒兮婀娜之織，弄杼兮軋軋之聲。** The other three matches all belonged to the embedded song in one prose-labelled work. This cohort offers exposure in one rhapsody and one song. [Primary protocol](../research/rank-miss-transfer.md) · [《素絲賦》](https://zh.wikisource.org/w/index.php?oldid=1975598) · [《桃源觀石壇記》](https://zh.wikisource.org/w/index.php?oldid=1973838)

After the zero training support became known, we specified a supplementary correction from the old feature audit. For a sentence with a single semicolon and unequal numbers of groups on its two sides, use their total character lengths in the existing balance feature. All existing model weights stay fixed. We sealed these additional forecasts before joining either fresh reading. This comparison is exploratory and shares the primary cohort. Replaying the earlier judgments, the correction moved the margin for **波旬下** and its comparator from **−0.575 to +0.446**, repairing one shared reversal. Every other eligible order in the earlier rhapsodies held. On the new texts it applied to five sentences and changed four scores, one in a rhapsody and three in prose. [Supplementary protocol](../research/rank-miss-boundary.md)

Before opening the grades, we also checked every possible within-work pair in the fresh sample. The correction changed **zero of 448** rhapsody orderings and **seven of 448** prose orderings. It lowered the score for **文璀璨，光紛華；況夫羅錦帳，繞香車，雙虹宛轉縈翠霞。**, the only fresh rhapsody target it affected. The sentence retained seventh place among the eight targets in its work. Whatever grade an editor gave it, this correction could not improve or worsen the rhapsody ranking on this draw. [張何《早秋望海上五色雲賦》](https://zh.wikisource.org/w/index.php?oldid=1978494)

## How the fresh rankings compared with the editors

Each eligible comparison uses two passages from the same work, one graded 7 and one graded 6. The table averages within each informative work first, giving all such works equal weight. Always giving 6 earns half credit because it ties every pair. These percentages describe a ranking decision, not accuracy at assigning absolute grades.

| Fresh test of 7 versus 6 | Pairs / works contributing | Frozen ranker | Matched 兮 | Semicolon correction | Released scorer | Always 6 |
|---|---:|---:|---:|---:|---:|---:|
| Primary editor, regulated 賦 | 37 / 6 | 34.2% | 34.2% | 34.2% | 45.6% | 50.0% |
| Second editor, regulated 賦 | 14 / 3 | 38.9% | 38.9% | 38.9% | 33.3% | 50.0% |
| Primary editor, prose-labelled works | 2 / 1 | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% |
| Second editor, prose-labelled works | 2 / 1 | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% |

**Why the raw counts look different.** On the primary reading the frozen ranker won 18/37 rhapsody pairs and the released scorer won 16/37. Eleven frozen-model wins came from twelve comparisons in 柳喜's 《日浴咸池賦》. Giving each work equal influence lowers the frozen ranker's overall score. On the second reading the respective counts were 3/14 and 1/14. The primary 95% interval for the frozen model's difference from the released scorer was **−52.4 to +19.4 percentage points**. Against always giving 6 it was **−41.0 to +12.6**. Neither interval resolves an advantage. The primary 兮 repair's paired difference from the frozen model was exactly zero in every resample. Across 999 within-work grade shuffles the frozen model averaged 49.4% and 50.8% on the primary and second rhapsody readings (one-sided p = .836 and .727). The analysis used 10,000 work-level bootstrap draws.

**Where the prose 7 came from.** Both editors gave **山藏瑞靄兮非所求，偶見桃花兮隨水流。** the only 7 in the nominal prose group. It belongs to the song introduced by 乃為謠曰. Its two comparisons with 6s therefore test the song against other passages in the same work. After the four source exclusions, neither editor supplied a 7 anywhere in the twelve remaining prose works. The strictly matched rhapsody sample gives 34.3% for the frozen ranker and both repairs, 43.7% for the released scorer, and 50.0% for the constant (28 comparisons in five works, primary editor). On the second reading the strict rhapsody results equal the full sample. [韋乾度《桃源觀石壇記》](https://zh.wikisource.org/w/index.php?oldid=1973838)

**How much the readings agreed.** The editors gave identical grades to 209/256 passages and were within one point on all 256. They agreed on six rhapsody 7s. The primary editor gave ten additional rhapsody passages a 7 that the second graded 6. These differences at the top change which within-work pairs qualify. In 喬潭's 《素絲賦》, both selected **當軒兮婀娜之織，弄杼兮軋軋之聲。** The other two matching-兮 sentences received 6 and 7 from the primary editor, and 5 and 6 from the second. Across both genres and both readings, **zero eligible 7-versus-6 pairs had matched medial 兮 on only one side**. Even a nonzero weight for this indicator would leave every one of those pair orders unchanged. The semicolon feature changed one side's numerical score in two primary and four second-reader rhapsody comparisons. Each retained its original order. [《素絲賦》](https://zh.wikisource.org/w/index.php?oldid=1975598)

**Secondary contrast with 5s.** The frozen ranker scored 63.8% on rhapsody 7 versus 5 on the primary reading (32 pairs, seven works) and 68.3% on the second (14 pairs, four works). The released scorer achieved 42.9% and 50.0%. Including both 5s and 6s gave 56.3% versus 42.3% on the primary rhapsody reading and 63.3% versus 50.0% on the second. The performance on 5s is a reason to report the harder 7-versus-6 endpoint separately.

## Texts and scope

The fresh sample comprises eight targets per work in 16 Tang regulated rhapsodies and 16 discursive texts, mostly records (記) and deliberative essays (議). Selection covered 249 candidate records. The two works in each match share a broad author-career period. Source selection reserved 735 earlier author names, 2,410 titles, 1,602 revisions and 6,277 recorded long text spans. All 32 displayed author names are distinct. The full paragraph corpus has 750 sentences. The analysis reproduced all 384 old target forecasts exactly and scored the new material on Gilbreth.

The source review identified four qualifications before the grades were joined. In pair 3, the dynastic biographies date 劉寬夫's service later than the anthology headnote. In pair 12, the debate containing 陳商's memorial dates to 845, after his examination period. In pair 14, three sampled targets from a prose record contain its embedded song. In pair 15, 李華, an alternate author for 《廚院新池記》, already appears in the research archive. The stricter sample therefore removes **four whole matched pairs**, leaving twelve rhapsodies and twelve prose works, with 192 targets. The archive preserves the witnesses, alternate credits and source exclusions. [Source qualifications and pinned editions](../research/rank-miss-source-qualifications.json) · [Dating and genre sensitivity](../research/rank-miss-source-sensitivity.md)

The endpoint is **written musical beauty (音律美)**. Two separate blind AI literary editors judged each target on a 1–7 scale in its supplied context before their ratings were joined to the predictions. The literary interpretations above belong to those readings. Independent expert and participant validation remain open. First-read ease (顺口) and listening 音律美 retain their separate final-stage protocols. This study uses no recordings.

### Editions in the fresh comparison

The source column shows each edition's printed author credit. Pair 15 carries the additional attribution described above.

| Match | Regulated rhapsody | Discursive text |
|---:|---|---|
| 1 | 彭殷賢 [《大廈賦》](https://zh.wikisource.org/w/index.php?oldid=8733224) | 裴子餘 [《廢隱太子等四廟議》](https://zh.wikisource.org/w/index.php?oldid=1981332) |
| 2 | 喬潭 [《素絲賦》](https://zh.wikisource.org/w/index.php?oldid=1975598) | 元行沖 [《父在為母及舅姨嫂叔服議》](https://zh.wikisource.org/w/index.php?oldid=8723190) |
| 3 | 陶拱 [《天晴景星見賦》](https://zh.wikisource.org/w/index.php?oldid=8735862) | 劉寬夫 [《𠜴竹記》](https://zh.wikisource.org/w/index.php?oldid=1496756) |
| 4 | 呂鎛 [《玉書賦》](https://zh.wikisource.org/w/index.php?oldid=1980856) | 李巽 [《駮尚書右僕射鄭珣瑜諡議》](https://zh.wikisource.org/w/index.php?oldid=8735332) |
| 5 | 鄭俞 [《性習相近遠賦》](https://zh.wikisource.org/w/index.php?oldid=1973098) | 趙讚 [《常平倉議》](https://zh.wikisource.org/w/index.php?oldid=1976182) |
| 6 | 呂潁 [《西域獻徑寸珠賦》](https://zh.wikisource.org/w/index.php?oldid=1974052) | 李漢 [《僕射不當受中丞侍郎拜議》](https://zh.wikisource.org/w/index.php?oldid=1970813) |
| 7 | 仲無頗 [《氣球賦》](https://zh.wikisource.org/w/index.php?oldid=1979395) | 李蘧 [《惠山寺記》](https://zh.wikisource.org/w/index.php?oldid=1975647) |
| 8 | 柳喜 [《日浴咸池賦》](https://zh.wikisource.org/w/index.php?oldid=1980802) | 盧子駿 [《彭城公寫經畫西方像記》](https://zh.wikisource.org/w/index.php?oldid=2632079) |
| 9 | 可頻瑜 [《畋獲非熊賦》](https://zh.wikisource.org/w/index.php?oldid=1973693) | 韋公肅 [《鄭餘慶私廟配祔議》](https://zh.wikisource.org/w/index.php?oldid=2365611) |
| 10 | 獨孤授 [《師貞丈人賦》](https://zh.wikisource.org/w/index.php?oldid=1973586) | 于頔 [《潭州法華院記》](https://zh.wikisource.org/w/index.php?oldid=2403673) |
| 11 | 馮韜 [《漢文帝幸細柳營賦》](https://zh.wikisource.org/w/index.php?oldid=1973406) | 韋籌 [《原仁論》](https://zh.wikisource.org/w/index.php?oldid=1976759) |
| 12 | 衛次公 [《渭水貫都賦》](https://zh.wikisource.org/w/index.php?oldid=1980914) | 陳商 [《東都置太廟議》](https://zh.wikisource.org/w/index.php?oldid=7904441) |
| 13 | 張少博 [《石硯賦》](https://zh.wikisource.org/w/index.php?oldid=8733540) | 陸淳 [《祀武成王議》](https://zh.wikisource.org/w/index.php?oldid=1970602) |
| 14 | 劉辟 [《如石投水賦》](https://zh.wikisource.org/w/index.php?oldid=1974091) | 韋乾度 [《桃源觀石壇記》](https://zh.wikisource.org/w/index.php?oldid=1973838) |
| 15 | 苗秀 [《魚登龍門賦》](https://zh.wikisource.org/w/index.php?oldid=1975081) | 李勉 [《廚院新池記》](https://zh.wikisource.org/w/index.php?oldid=1980074) |
| 16 | 張何 [《早秋望海上五色雲賦》](https://zh.wikisource.org/w/index.php?oldid=1978494) | 李直方 [《邠州節度使院壁記》](https://zh.wikisource.org/w/index.php?oldid=1980143) |

## Gilbreth record

The private run is `$SHUNKOU_ROOT/results/rank-miss-transfer-KhVMoUam`. Source selection and primary prediction ran in jobs `12639070` and `12639102`. The primary forecasts have SHA-256 `233a64891b7df74aa9d33651abdc6ec4d7b3424d26df8107f62d6c0f9db7fe7c`. The supplementary forecast from job `12639183` has SHA-256 `efcf39559c16aa9d794eb8335a215f8cca3092eb30b13176291ad6f91a23b944`. Both reference the same anonymous packet. The two submissions were checked against all 256 blind IDs and each target quotation before analysis.

Job `12639274` computed both primary editorial comparisons. Job `12639437` computed the supplementary and source-exclusion results. Jobs `12639445` and `12639446` independently recounted outcomes from the private submissions and verified the primary and supplementary forecasts, including each changed pair and each informative work's denominator. Source review checked all accepted and rejected records against the archived reservations, witness revisions and catalogue credits. The complete research archive, raw readings and numerical results are on Gilbreth. [Verification and replay](../hpc/README.md#auditing-7-versus-6-misses-and-testing-written-phrasing)
