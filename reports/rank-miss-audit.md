# Where the pair-trained model reversed a 7 and a 6

This retrospective audit covers every eligible comparison in the 16 Tang parallel fu (駢賦) in [the frozen-model replication](within-work-replication.md). It asks which sentences a text model ranks above one another for written musical beauty (音律美). The reference grades came from two separate, masked computational editorial readings of the same passages. Neither reading supplies expert or participant ground truth. Read-aloud ease (順口) has its own production endpoint.

## Findings from the archived predictions

Both readers gave 7 to the same seven sentences among 128 fu targets. Seven works supplied a within-work 7 and 6. The other nine supplied no eligible comparison. Across the two readings there were 20 distinct ordered comparisons. The two readers shared 17. The primary reader alone counted W25-S017 as a 6, while the second reader alone counted W07-S020 and W15-S025 as 6s. In each case the other grade was 5. Overall the readers agreed on 103 of 128 fu grades.

| Reference | Eligible pairs | Frozen pair ranker, wins / losses / ties | Current model, wins / losses / ties | Always 6, wins / losses / ties | Equal-work concordance, frozen / current / always 6 |
|---|---:|---|---|---|---|
| Primary | 18 | 10 / 8 / 0 | 11 / 7 / 0 | 0 / 0 / 18 | .607 / .631 / .500 |
| Second | 19 | 12 / 7 / 0 | 12 / 7 / 0 | 0 / 0 / 19 | .645 / .662 / .500 |

A win means the model scored the editorial 7 higher. Concordance gives ties half credit, calculates the proportion in each eligible work, and averages those work proportions. The two submission totals include overlapping comparisons. Their losses come from **five distinct 7s**.

| Fu with an eligible comparison | Frozen wins / losses, primary | Frozen wins / losses, second | Current wins / losses, primary | Current wins / losses, second |
|---|---:|---:|---:|---:|
| [鄭絪《初日照露盤賦》 W07](https://zh.wikisource.org/w/index.php?oldid=1981388) | 2 / 2 | 3 / 2 | 3 / 1 | 4 / 1 |
| [陸瑰《曲水杯賦》 W11](https://zh.wikisource.org/w/index.php?oldid=1980726) | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 |
| [韋琮《月明星稀賦》 W13](https://zh.wikisource.org/w/index.php?oldid=1973415) | 3 / 1 | 3 / 1 | 2 / 2 | 2 / 2 |
| [李君房《清濟貫濁河賦》 W15](https://zh.wikisource.org/w/index.php?oldid=8733510) | 1 / 1 | 2 / 1 | 1 / 1 | 1 / 2 |
| [李子卿《興唐寺聖容瑞光賦》 W17](https://zh.wikisource.org/w/index.php?oldid=1972865) | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| [高孚《白雲起封中賦》 W19](https://zh.wikisource.org/w/index.php?oldid=1980788) | 2 / 0 | 2 / 0 | 1 / 1 | 1 / 1 |
| [楊宏真《一鶚賦》 W25](https://zh.wikisource.org/w/index.php?oldid=1975973) | 0 / 3 | 0 / 2 | 2 / 1 | 2 / 0 |

W01, W03, W05, W09, W21, W23, W27, W29 and W31 had no 7. Titles, edition revisions, authors and full text are in the prior archive's source manifest. Quoted witnesses are public-domain ancient texts transcribed by Chinese Wikisource contributors under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Every distinct reversal

The margins are the archived 7 utility minus the archived 6 utility. A negative number gives the size of the reversal in the frozen ranker's arbitrary units. The current column is the difference on the released model's own scale. Its magnitude is meaningful only within that column. The preceding table links each work ID to its text edition.

| Work | Editorial 7 | Editorial 6 ranked above it | Frozen margin | Current margin | Readers counting the pair |
|---|---|---|---:|---:|---|
| W07 | S023 日華映兮光複臨，露彩揚兮色彌深。 | S006 承露華以逾明，焜霽色而共曉。 | −.0085 | +.1487 | Both |
| W07 | S023 同上 | S016 豈有屑瓊蕊、泫珠露，冀靈物之來遊，望神人之自遇。 | −.1586 | +.4024 | Both |
| W13 | S015 離離兮弄影如晦，皎皎兮澄明不流。 | S005 衝融者寥落或存，隱映者蒼茫自昧。 | −.0710 | −.1029 | Both |
| W15 | S012 遠而望之，孤煙橫於曲渚；迫而察也，霜練引於靈源。 | S022 何必溱洧之陽，然後濯其發；寧俟滄浪之畔，然後澡其纓。 | −.5296 | −.1080 | Both |
| W17 | S009 波旬下，回祿升，爍寶刹，炘金繩；忽星透而泉噴，遂煙消而氣澄。 | S027 泛兮墊溺之濟巨川，煥乎重昏之照初旭。 | −.5747 | −.3685 | Both |
| W25 | S010 雙眸電擊，六翮雲浮。 | S002 不翩翻以群萃，自耿介以孤貞。 | −.6959 | +.0814 | Both |
| W25 | S010 同上 | S017 自樂其絕侶，無求於得朋。 | −.5327 | −.0417 | Primary only |
| W25 | S010 同上 | S025 想像乎八紘之間，視遠如邇；隱映乎九霄之際，出有入無。 | −.4026 | +.5222 | Both |

## What the two readings favored

The two readers both described the pause on 兮 in W07 and W13. In W07, the two fixed positions lead to the answering endings 臨 and 深. In W13, 離離 and 皎皎 establish matching openings before the turn from moving shadow to steady light. The 6s also have audible organization on a silent reading. W07-S016 broadens short offerings into longer clauses, and W13-S005 has two carefully balanced clauses. A generic reward for symmetry would apply on both sides.

In W15 the readers described the shift from distant smoke to near white silk. The 6 repeats 然後 in both halves and itself has an attractive return. In W17 both readings stressed four three-character blows, then two six-character clauses that clear the air. In W25 both stressed the contrast between lightning-fast eyes and wings hanging aloft, carried by just two four-character clauses. Three primary misses there concern that single compressed image. These explanations describe the editorial judgments. They do not establish how the passages would sound to a listener.

Two successfully ordered passages guard against reading too much into the misses. In W11, **乘波而潏潏回疾，入曲而悠悠轉遲。** already beats its eligible 6. In W19, **不漠漠以四散，直亭亭於上頭。** already beats both eligible 6s. A candidate that rewards corresponding doubled syllables may reinforce existing wins as well as recover losses. W17's winning 6 above also carries an exclamatory particle in each half, 泛兮／煥乎. The presence of a particle alone gives little guidance about the intended ordering.

## Which parts of the ranker produced each reversal?

**Established results from the model replay.** The length term gives longer sentences an advantage. It was the largest adverse term in four of the eight distinct reversals, including all three comparisons against the eight characters of 雙眸電擊，六翮雲浮. Three other reversals had different leading terms. W07-S006 benefited from resemblance to neighboring grammatical frames, W15-S022 from the relative lengths of adjacent clauses, and W17-S027 from balance between the two sentence halves. In the remaining comparison, W13-S005 benefited most from historical foot-tone alternation. The model contains no explicit measure of a coordinated medial 兮 or of how a change in image relates to timing.

W17 shows how punctuation enters the calculation. The archived half-balance rule cuts an even number of clauses at the numerical midpoint. It divides the six clause lengths 3, 3, 3, 3, 6, 6 into **3–3–3 versus 3–6–6**. The readers instead heard **four triplets followed by two sixes**. The 6 has two equal eight-character clauses and receives full half-balance credit. In W15 the adjacent-length feature gives 6–5–6–5 in the 6 a higher value than 4–6–4–6 in the 7, although each sentence repeats its own pattern exactly.

A positive contribution favors the editorial 7. Each column adds to its frozen margin, up to rounding. The eight loss columns follow the reversal table in order and are identified by the 6's sentence ID. The last two columns are correct orderings of the same 7s in W15 and W17. In W15, the comparator was **以清激濁兮，洪河之中。** In W17, it was **不然者，何以垂其拱而鏡清四海，建其像而燭耀三天？** The balance of adjacent clause lengths contributed +.664 to that W17 win, even though balance between sentence halves contributed −.651. These entries are exact linear-score decompositions rounded to three decimals. They explain the scorer's arithmetic. Their values depend on the trained weights and the other features present.

| Feature contribution | W07 S006 | W07 S016 | W13 S005 | W15 S022 | W17 S027 | W25 S002 | W25 S017 | W25 S025 | W15 S002 win | W17 S002 win |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sentence length (log characters) | +.152 | −.352 | 0 | −.094 | +.400 | −.400 | −.220 | −.998 | +.788 | +.132 |
| Four- and six-character clause share | +.124 | +.083 | 0 | −.062 | −.041 | 0 | −.124 | −.062 | −.062 | −.041 |
| Adjacent clause length balance | 0 | +.237 | 0 | −.316 | −.190 | 0 | 0 | +.813 | −.253 | +.664 |
| Foot tone alternation (廣韻) | +.020 | −.058 | −.109 | +.061 | +.122 | −.122 | −.122 | −.122 | +.122 | +.140 |
| Clause-end tone alternation (廣韻) | +.020 | +.020 | 0 | 0 | 0 | 0 | 0 | −.023 | −.005 | −.023 |
| End-tone opposition in equal clauses (廣韻) | −.177 | −.177 | 0 | 0 | 0 | 0 | 0 | +.177 | 0 | +.177 |
| Within-sentence end-rhyme recurrence (廣韻) | −.021 | −.021 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Within-sentence end-rhyme recurrence (平水韻) | +.010 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Cross-line rhyme (廣韻) | +.055 | 0 | −.083 | 0 | +.111 | −.083 | −.083 | −.041 | +.030 | +.055 |
| Cross-line rhyme (平水韻) | −.063 | −.042 | +.028 | +.014 | −.025 | −.056 | 0 | −.035 | +.011 | −.025 |
| Neighboring clause shape | +.044 | −.098 | +.093 | −.132 | +.069 | −.034 | +.017 | −.111 | −.006 | +.026 |
| Neighboring positional echo | +.116 | +.053 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Balance between sentence halves | 0 | +.370 | 0 | 0 | −1.021 | 0 | 0 | 0 | +.511 | −.651 |
| Neighboring whole grammatical frame | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Neighboring member-frame coverage | −.289 | −.173 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Three-line grammatical frame | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total margin** | **−.009** | **−.159** | **−.071** | **−.530** | **−.575** | **−.696** | **−.533** | **−.403** | **+1.135** | **+.454** |

**Project hypothesis.** The transfer study tests whether two adjacent equal-length clauses carrying 兮 at the same interior position provide information missing from the frozen score. W07 and W13 motivated that decision. Whether it generalizes must be assessed in independent works. The other failures documented here remain separate hypotheses, particularly the weight given to length in W25 and the division into equal halves in W17. Handling the three W25 misses at once would change three pair counts while affecting one passage. [Frozen transfer protocol](../research/rank-miss-transfer.md)

## Gilbreth record

Job `12639086` replayed every target in the old packet and reproduced the frozen, current and constant predictions with maximum absolute error zero. It verified the original forecast, source and both editorial submission fingerprints and reconstructed each frozen pair margin from its 16 component differences. The detailed audit includes all 20 distinct comparisons, both readers’ grade, anchored quotation and rationale for each side, full lines, model margins and individual feature differences. It also records empty works. Reader-level records remain in the private Gilbreth archive.

- Original data and code: `$SHUNKOU_ROOT/results/rank-replication-u1tb9xkg`.
- Detailed inventory: `$SHUNKOU_ROOT/results/rank-miss-transfer-KhVMoUam/audit/prior-fu-seven-six.json`, SHA-256 `9f8b4543fbffb2326ac275d90c20b9032c21a4ea0728f73962b61a626209a6fd`.
- Run the [audit script](../hpc/rank-miss-audit.py) with the original archive’s `code` directory on `PYTHONPATH`, using the Stage 4 Python environment. Give it the project root and a separate output study directory. The private output is write-once.
