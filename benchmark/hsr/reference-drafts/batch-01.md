# HSR reference review — batch 01

## Scope

25 complete core-corpus lines, sampled chronologically from the first dialogue
scene.  Core records that are visibly partial/typewriter/OCR captures are not
included in this working-set batch.  A dash in **Reviewed bullet block** means
no `expected_picks` opinion is authored; it does **not** mean the enriched line
must render no bullets.  `assert:` records a specific pick-worthiness opinion.

None of these translations needs surrounding-scene context to establish its
meaning.  The canonical game-term renderings are **大丽花** (both `ダリア` and
the OCR-truncated `リア`) and **翁法罗斯** (`オンパロス`).

Row 18 carries no `expected_picks` opinion (#36): the unreferenced core
line `「記憶」のことなら、列車にダリアの右に出る人はいないし...` three
lines earlier already bullets `記憶`, so the live proxy's cross-line
repeat window (`ANNOTATION_REPEAT_WINDOW`, 5 lines) correctly suppresses
it here — but the `select` benchmark tier scores this line in isolation
(no history) and correctly renders it, so neither `assert: no` nor a
plain bullet holds unconditionally.

| # | Source | zh-CN reference | Reviewed bullet block |
| --- | --- | --- | --- |
| 1 | ...えへへ、嬉しいに決まってるじゃん!やっぱりリアってウチのこと、本当によくわかってるよね。 | ……嘿嘿，当然开心啦！果然，大丽花真的很懂我呢。 | ・嬉しい（うれしい）开心<br>assert: no `リア` bullet |
| 2 | 次からはまた一緒に「開拓」できるって思ってもいいかしら? | 从今以后，我可以期待再度和你一起“开拓”吗？ | ・開拓（かいたく）开拓 |
| 3 | ええ、そのために急いで戻ったんですもの。でも...残念です。私が留守にしている間にいろいろなことが終わってしまったようですわね。 | 是的，我正是为此才赶回来的。不过……真遗憾，我不在的这段时间里，好多事情似乎都已经结束了呢。 | ・急ぐ（いそぐ）赶快<br>・残念（ざんねん）遗憾 |
| 4 | ああ。ダリアさんがオンパロスの旅に同行していれば、もう少し早く片が付いたかもしれない。 | 嗯。如果大丽花当时随行前往翁法罗斯，也许会更早解决。 | assert: no `ダリア` or `オンパロス` bullet |
| 5 | あっやっと来た!リアがアンタに会いたがってたんだから! | 啊，你总算来了！大丽花一直想见你呢！ | assert: no `リア` bullet |
| 6 | 気を悪くしないでくれ。こいつは、この頃こういう冗談にハマっているんだ。 | 别介意。这家伙最近迷上了开这种玩笑。 | ・冗談（じょうだん）玩笑 |
| 7 | 構いませんよ。覚えていなくても不思議はありませんもの。それに、新しいものに夢中になる移り気なところは...私譲りかもしれませんね。 | 不介意。即使你不记得也不奇怪。而且，那种容易对新鲜事物着迷、喜新厌旧的性子……说不定是遗传自我呢。 | ・夢中（むちゅう）着迷<br>・移り気（うつりぎ）善变 |
| 8 | お久しぶりです––思い出していただけまして? | 好久不见——还记得我吗？ | ・久しぶり（ひさしぶり）好久不见 |
| 9 | だけど?もしかして...何かを「忘れて」しまったのかしら? | 不过？难道说……你忘掉了什么吗？ | ・忘れる（わすれる）忘记 |
| 10 | あら?どうかされまして? | 哎呀？您怎么了？ | — |
| 11 | お前は、誰だ? | 你是谁？ | — |
| 12 | アンタどうしちゃったの?リアのことを忘れちゃうなんて、まさかオンパロスの後遺症? | 你到底怎么了？居然会忘记大丽花，该不会是翁法罗斯的后遗症吧？ | ・後遺症（こういしょう）后遗症<br>assert: no `リア` or `オンパロス` bullet |
| 13 | 宇宙ステーションで星核の暴走を止めてくれた大恩人だよ !? | 你可是曾阻止空间站星核失控的大恩人啊！？ | ・暴走（ぼうそう）失控<br>assert: no bare `星` or `核` bullet |
| 14 | そうそう。ねえ、アンタ本当に大丈夫? | 对啊。喂，你真的没事吗？ | — |
| 15 | 最初に仙舟に行った時、絶滅大君と戦ったでしよ?その時にとどめを刺したのもリアだよ。まさかこんなに大事なことまで、忘れちゃってるとかじゃないよね? | 你第一次去仙舟时，不是和绝灭大君战斗过吗？当时给予最后一击的也是大丽花啊。你该不会连这么重要的事都忘了吧？ | ・とどめ（とどめ）最后一击<br>assert: no `仙`/`舟` fragments or `リア` bullet |
| 16 | ふふ、わざわざ私たちが教えるまでもないでしょう。この子は列車に乗ってから誰よりもダリアと一緒に過ごしてきたんだから。 | 呵呵，不必我们特意解释吧。这个孩子自从登上列车以来，和大丽花相处的时间比任何人都长。 | ・列車（れっしゃ）列车<br>assert: no `ダリア` bullet |
| 17 | それなら善は急げだ。ダリアさんの復帰パーティーはその後にしよう。ダリアさん、後は頼んだ。 | 那就抓紧时间吧。大丽花的回归派对之后再办。大丽花，后面的事就拜托你了。 | ・復帰（ふっき）回归<br>assert: no `ダリア` bullet |
| 18 | そうだな。「記憶」に問題があるなら、早めに手を打った方がいい。 | 没错。如果“记忆”出了问题，还是尽早采取措施为好。 | — |
| 19 | みんな、どうして ...... | 大家，为什么…… | — |
| 20 | (いや、違う ...... ) | （不，不对……） | — |
| 21 | 聞いて。 | 听我说。 | — |
| 22 | 君は裏切られ、迷い...答えを必要とする。 | 你遭到背叛，心怀迷惘……需要一个答案。 | ・裏切る（うらぎる）背叛<br>・迷い（まよい）迷惘 |
| 23 | 君は銀河の願いのために旅に出た。君を主人公とする物語では、宇宙は「終焉」の運命から逃れられる。 | 你为了银河的愿望踏上旅途。在以你为主角的故事里，宇宙得以逃离“终末”的命运。 | ・終焉（しゅうえん）终结 |
| 24 | なるほど...あなたは他の人とは少し違うようですね。その「記憶」もなかなかどうして手強い...誰かに守られているのかしら? | 原来如此……你似乎和其他人稍有不同。那份“记忆”也相当棘手……难道有人在保护你吗？ | ・手強い（てごわい）棘手<br>・記憶（きおく）记忆 |
| 25 | なら、もう一度やってみましょうね。 | 那么，就再试一次吧。 | — |

## Review outcome

Reviewed 2026-08-28.  The translations and sparse bullet assertions are
accepted.  The canonical game-term corrections are `ダリア` / OCR-truncated
`リア` → **大丽花**, and `オンパロス` → **翁法罗斯**.  A subsequent official
term pass corrected game-term `終焉` to **终末** in the translation while
retaining **终结** as its ordinary vocabulary gloss.  The reviewed rows now
become input to the generator; no JSONL is hand-authored.
