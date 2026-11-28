# Does a smaller length weight improve the ordering of two passages?

**Finding.** Halving the length weight repaired one fresh 7-versus-6 ordering and spoiled another on the primary blind reading of parallel prose (骈文). The smaller weight, frozen ranker, released scorer and always giving 6 all earned **50%** across those two comparisons. The second editor supplied one different eligible pair and favored the shorter sentence, as did the released scorer. Neither reading supplied a prose 7-versus-6 comparison. Keep the released scorer. The fresh evidence gives no basis for reducing the length weight across the board.

## What the fresh 7s and 6s showed

| Independent AI reading | Eligible pairs / works | Half length weight | Frozen ranker | Released scorer | Always 6 |
|---|---:|---:|---:|---:|---:|
| Primary, regulated 賦 | 2 / 2 | 1 win, 50% | 1 win, 50% | 1 win, 50% | 2 ties, 50% |
| Second, regulated 賦 | 1 / 1 | 1 win, 100% | 0 wins, 0% | 1 win, 100% | 1 tie, 50% |
| Primary, discursive prose | 0 / 0 | — | — | — | — |
| Second, discursive prose | 0 / 0 | — | — | — | — |

The two editors agreed on the direction of the primary editor's two comparisons even though they assigned different absolute grades. Below, grades are shown as **shorter sentence / longer sentence**. The half-weight model preferred the shorter sentence in every selected pair. The released scorer also chose the shorter sentence in all three pairs listed here.

| Work | Shorter sentence | Longer sentence | Primary grades | Second grades |
|---|---|---|---:|---:|
| 王損之《曙觀秋河賦》 | 遠想牽牛，漸失迢迢之狀；搖思弄杼，無聞軋軋之聲。 | 可以玩清光，狎餘景，分暉爽亮，向曉色而亭亭；遠勢縱橫，帶秋光之耿耿。 | **7 / 6** | 7 / 5 |
| 潘存實《晨光麗仙掌賦》 | 昭昭以臨，峨峨莫匹。 | 初分焜耀，訝仿佛以成文；俯掬清光，信爛漫而入手。 | **6 / 7** | 5 / 6 |
| 王損之《曙觀秋河賦》 | 輕暉幕幕，遠景蕭蕭，色分隱映，光凝泬寥。 | 發跡無際，淩虛不傾，積曙色之牢落，涵爽氣之淒清，疑曳練而勢遠，訝殘虹而體輕。 | 7 / 7 | **7 / 6** |

In the first pair, both editors gave the 20-character sentence a 7. Its answering **迢迢／軋軋** carry the passage from a figure fading in the distance to a loom whose very sound the line says cannot be heard. The lighter length weight helped. In the second pair, both editors preferred the 20-character sentence to the eight-character one. The primary editor singled out the repeated four-and-six movement from light forming a pattern to light seeming to gather in the hand. Here the lighter weight damaged the ordering. In the third pair, the primary editor found both the four short measures and the longer silk-and-rainbow cadence exceptional. The second preferred the four short measures. These explanations come from the masked editorial responses. [王損之's text](https://zh.wikisource.org/w/index.php?oldid=1975864) · [潘存實's text](https://zh.wikisource.org/w/index.php?oldid=1974057)

**Coverage and uncertainty.** Of the 37 rhapsody pairs, 13 received equal grades from the primary editor, 22 received another grade combination, and only two supplied a 7 against a 6. The second editor tied ten and supplied one eligible pair. There was no pair that both editors graded exactly 7 versus 6. Across all 146 sentences their grades agreed exactly on 95 and fell within one point on all 146. In prose, the primary editor assigned four individual 7s and the second assigned one. No preselected partner of any of those 7s was graded 6 by the same editor.

For the primary comparison, the half-weight model's advantage over the frozen ranker was zero, with a paired 95% bootstrap interval from **−100 to +100 percentage points**. Against the released scorer it was zero on each observed pair because both methods made the same choices. The interval against the constant was −50 to +50 points. Randomly swapping the two grades within each observed pair yields a one-sided probability of .75 for the observed half-weight result or better. The one eligible work in the second reading cannot estimate between-work uncertainty. The prespecified criterion for advancement failed.

## Secondary comparisons

Giving every informative work equal weight produced the following concordances. The all-unequal comparison includes every grade difference. It can illuminate the broader pattern even when the strict 7-versus-6 endpoint is sparse, but it answers a different question.

| All unequal grades | Eligible pairs / works | Half length weight | Frozen ranker | Released scorer | Always 6 |
|---|---:|---:|---:|---:|---:|
| Primary, regulated 賦 | 24 / 10 | 40.8% | 59.2% | 45.0% | 50.0% |
| Second, regulated 賦 | 27 / 10 | 47.5% | 52.5% | 57.5% | 50.0% |
| Primary, discursive prose | 27 / 10 | 61.7% | 38.3% | 55.0% | 50.0% |
| Second, discursive prose | 29 / 10 | 52.5% | 47.5% | 58.3% | 50.0% |

Across both readings, reducing the weight favored the editor's choice less often in the rhapsodies and more often in prose than the frozen ranker. All four paired work-resampling intervals for those differences included zero. On the primary reading the 7-versus-5 comparison yielded one half-weight win out of two in rhapsodies and none out of two in prose. On the second reading it yielded two wins out of four in rhapsodies and no eligible prose pairs.

## Why test length

The original pair-trained model gives longer sentences a positive contribution to written musical beauty (音律美). In the preceding diagnostic study, character count was the largest disadvantage in four of eight distinct reversals. Three of those four involved **雙眸電擊，六翮雲浮。** The two blind AI editors valued the contrast between the eyes striking like lightning and the wings poised in the clouds. The observation motivated a hypothesis about how the scorer handles compression. [All eight reversals](rank-miss-audit.md) · [楊宏真《一鶚賦》](https://zh.wikisource.org/w/index.php?oldid=1975973)

We reduced the coefficient on standardized log Han-character count from **0.55834 to 0.27917**, exactly one half. Both weights use the frozen model's training mean and scale. All other features and coefficients stay fixed. Replaying only the old diagnostic comparisons, the change recovered two errors for each editor and lost no prior win. It raised **日華映兮光複臨，露彩揚兮色彌深。** just above the longer passage ending **望神人之自遇**, and **雙眸電擊，六翮雲浮。** above the longer passage ending **出有入無**. Those two examples supplied the motivation and carry no independent evidence about new works.

## What counts as a test

We searched new works for sentences from the same work on which the two weights give opposite rankings. In every reversal, the reduced-weight model prefers the shorter sentence and the original frozen model prefers the longer. The released scorer can side with either. Always giving 6 ties the pair and earns half credit. The models use complete paragraphs. Each of two blind AI editors received individual sentences in shuffled order, with up to two surrounding sentences on either side. Neither saw the pairings or scores. Each editor used the 1–7 written 音律美 scale and anchored each grade in an exact quotation.

Only the preselected pair qualifies if one member receives 7 and its partner receives 6. Giving a 7 and a 6 elsewhere in the same work creates no extra comparison. Each measured work receives equal weight. Confidence intervals resample entire period matches, preserving the pairing of rhapsody and prose. The exact conditional test checks how often random swaps of the two grades within the eligible disjoint pairs would give a result at least as favorable to the smaller weight. This is a study of disagreements between the models. It cannot establish how often changing the weight would help across ordinary prose. [Protocol and source amendment](../research/length-challenge.md)

## How often the smaller weight changed an ordering

The source search reserved 890 earlier author names, 2,673 titles, 1,779 edition revisions and 6,873 long text spans. All 670 eligible anthology volume catalogues yielded twelve broadly period-matched pairs of works, four short of the original plan. Replaying the unchanged draw reproduced the same twelve pairs. Of the 562 sentences in their complete paragraphs, 552 met the length and uniqueness criteria. The source reviewer removed two entire period matches before final selection. 盧宏正's record looks back on the deceased 憲宗, whereas the anthology dated its author by his 元和 examination. 鄭吉's 860 colophon explicitly places the writing after 宣宗's burial. The ten retained matches contain ten Tang regulated rhapsodies (律賦) and ten records or deliberative essays. The matching is on broad periods of author activity. Only some individual texts can be dated independently. [Source audit with pinned witnesses](../research/length-challenge-source-review.json) · [盧宏正's record](https://zh.wikisource.org/w/index.php?oldid=1971939) · [鄭吉's colophon](https://zh.wikisource.org/w/index.php?oldid=1981346)

| Retained genre | Eligible sentences | All within-work pairs | Strict reversals | Disjoint pairs graded | Median characters, shorter / longer |
|---|---:|---:|---:|---:|---:|
| Regulated 賦 | 231 | 2,885 | 258 (8.9%) | 37 | 12 / 20 |
| Discursive prose | 190 | 1,994 | 261 (13.1%) | 36 | 12.5 / 27 |

We graded a maximum of four disjoint pairs per work so a single exceptional sentence could contribute only once. All twenty works supplied disagreements. Of the selected pairs, the released scorer already preferred the shorter member in 23/37 rhapsody pairs and 20/36 prose pairs. It produced no ties. The old and new rankers necessarily have complementary accuracy on every eligible challenge pair because one always prefers the shorter member and one always prefers the longer.

## Fresh editions

These works were fresh to the project’s training and screened evaluation inventory. Exposure during the AI editors’ prior training is unknown. The ancient texts are public domain, and the pinned Chinese Wikisource transcriptions carry CC BY-SA 4.0 attribution in the source manifest. Edition punctuation is part of the input.

| Period match | Regulated rhapsody | Prose |
|---:|---|---|
| 1 | 白行簡 [《文王葬枯骨賦》](https://zh.wikisource.org/w/index.php?oldid=2151334) | 高參 [《漢高祖偽遊雲夢議》](https://zh.wikisource.org/w/index.php?oldid=1978232) |
| 2 | 王損之 [《曙觀秋河賦》](https://zh.wikisource.org/w/index.php?oldid=1975864) | 馬總 [《鄆州刺史廳壁記》](https://zh.wikisource.org/w/index.php?oldid=1973031) |
| 3 | 崔護 [《屈刀為鏡賦》](https://zh.wikisource.org/w/index.php?oldid=1980869) | 劉丹 [《西郭橋記》](https://zh.wikisource.org/w/index.php?oldid=1980631) |
| 4 | 石貫 [《藉田賦》](https://zh.wikisource.org/w/index.php?oldid=1971651) | 張磻 [《新移麗陽廟記》](https://zh.wikisource.org/w/index.php?oldid=1974118) |
| 6 | 宋言 [《漁父辭劍賦》](https://zh.wikisource.org/w/index.php?oldid=1975004) | 王展 [《白郎岩記》](https://zh.wikisource.org/w/index.php?oldid=1974254) |
| 7 | 潘存實 [《晨光麗仙掌賦》](https://zh.wikisource.org/w/index.php?oldid=1974057) | 彭偃 [《刪汰僧道議》](https://zh.wikisource.org/w/index.php?oldid=1979702) |
| 8 | 張敦實 [《積薪賦》](https://zh.wikisource.org/w/index.php?oldid=1974029) | 李吉甫 [《編次鄭欽悅辨大同古銘記》](https://zh.wikisource.org/w/index.php?oldid=1974962) |
| 9 | 薛存誠 [《禎石賦》](https://zh.wikisource.org/w/index.php?oldid=1974800) | 李紳 [《蘇州畫龍記》](https://zh.wikisource.org/w/index.php?oldid=1978788) |
| 11 | 黎逢 [《人不學不知道賦》](https://zh.wikisource.org/w/index.php?oldid=1979654) | 王涇 [《中宗廟主當遷議》](https://zh.wikisource.org/w/index.php?oldid=8728522) |
| 12 | 李益 [《詩有六義賦》](https://zh.wikisource.org/w/index.php?oldid=1972894) | 路隨 [《不載元韶事跡議》](https://zh.wikisource.org/w/index.php?oldid=1978757) |

## Gilbreth record and outcome

The private archive is `$SHUNKOU_ROOT/results/length-challenge-20261128b`. Job `12639642` preserved the original exhausted screen. Job `12639688` sealed its twelve full source matches. Source jobs `12639705` and `12639713` independently checked the selection and author variants. GPU job `12639689` reproduced all 640 archived forecasts exactly and scored all 552 eligible new targets. Job `12639731` froze the selected predictions, with SHA-256 `95d5c7557ca258b3c933a07a7a526299cc3d46efbfb93d4514693a6b4e39d53a`, before the two anonymous readings began. Job `12639740` independently reconstructed the length changes, the enumeration and the maximum disjoint-pair counts. Jobs `12639814` and `12639815` evaluated the blind grades, checked every selected pair against the original submissions, and recounted the work-level intervals. The corpus, full forecasts and individual responses are stored on Gilbreth. [Verification instructions](../hpc/README.md#half-length-weight-reversal-challenge)

The endpoint is written 音律美. First-read ease (顺口) has its own read-aloud outcome. Listening and read-aloud participant validation remain for the final stage.
