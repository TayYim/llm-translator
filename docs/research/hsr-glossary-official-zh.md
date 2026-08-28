# Honkai: Star Rail glossary — official Chinese localization

## Scope and method

This is a source pass for the HSR game glossary, not an inference from individual
benchmark lines. The canonical strings below are taken from HoYoverse/MiHoYo's
Chinese game website and product pages. The product page identifies the game as
《崩坏：星穹铁道》 and uses the strings “星穹列车” and “奇物” in its description
of the game's setting and systems. The official version notice supplies the setting
label “仙舟『罗浮』”. [Official product description](https://sr.mihoyo.com/terms/features)
[Official 2.7 notice](https://sr.mihoyo.com/news/127241?nav=home&utmmedium=xr5ds)

The repository's settled layer rule is: if a game term contains an ordinary word,
the annotation bullet explains the ordinary word, while the translation preserves
the game's rendering; a pure name is not selected for a bullet. [Project context](../../CONTEXT.md)
[Issue rule](https://github.com/TayYim/llm-translator/issues/24)

## Canonical rows

| Canonical zh string | Source-backed game use | Ordinary-word gloss in annotation | Rendering in translation | Selection treatment |
|---|---|---|---|---|
| **三月七** | Character name. The official character page labels the character “三月七 / March 7th” and says she names herself after the date of her new life. [Official character page](https://sr.mihoyo.com/main?nav=world) | None: this is a pure character name, not a vocabulary gloss. | Preserve **三月七**. | Suppress from bullets; register as one atomic game term so it cannot be split into `三月` + `七` (and leave no bare `月` bullet). |
| **星穹列车** | The official product description says the player “登上星穹列车”; the official world page presents the Astral Express character group under this setting. [Official product description](https://sr.mihoyo.com/terms/features) [Official world page](https://sr.mihoyo.com/main?nav=world) | **列车** → “列车” (the ordinary vehicle word). This is the component gloss, not a replacement for the game's full name. | Preserve **星穹列车** as the game rendering. | Register the full phrase atomically for segmentation. If an annotation candidate is the ordinary lexical component, keep its plain gloss (`列車` → `列车`) rather than explaining the game's lore. |
| **仙舟** | Game-world/faction setting term. An official version notice names the story area “仙舟『罗浮』”; the official product description separately describes the long-lived alliance setting. [Official 2.7 notice](https://sr.mihoyo.com/news/127241?nav=home&utmmedium=xr5ds) [Official product description](https://sr.mihoyo.com/terms/features) | Do not invent a lexical gloss from the characters. The official sources establish **仙舟** as a game setting label, not an ordinary Japanese vocabulary item needing a bullet explanation. | Preserve **仙舟** (and compounds such as **仙舟「罗浮」**) as the game rendering. | Register atomically and suppress as a game proper/setting term; do not emit `仙` or `舟` fragments. |
| **丹恒** | Character name. The official world page labels the character “丹恒 / Dan Heng” and describes him as a member of the train's journey. [Official world page](https://sr.mihoyo.com/main?nav=world) | None: pure character name. | Preserve **丹恒**. | Suppress from bullets and register atomically. |
| **奇物** | Game-system category. The official product page describes the Simulated Universe as containing “祝福”和“奇物”; official version notices likewise list new “奇物” as content in the mode. [Official product description](https://sr.mihoyo.com/terms/features) [Official 3.8 notice](https://sr.mihoyo.com/news/161408) | Plain explanatory gloss: **奇异物品**. This expands the ordinary Chinese compound; it is not a claim that the game has a separate localized name. | Preserve **奇物** when the source line is referring to the game category. | Keep as an atomic game term for prompt terminology. Unlike a pure name, it may remain a bullet when selected as vocabulary; use the plain explanatory gloss, not a lore/system description. |

## Conclusions for `games/hsr/terms`

1. The minimum canonical set is **三月七**, **星穹列车**, **仙舟**, **丹恒**, and
   **奇物**, with the exact simplified-character spellings shown above. Each string
   is attested in an official Chinese product, world, or version page. [Official product description](https://sr.mihoyo.com/terms/features)
   [Official world page](https://sr.mihoyo.com/main?nav=world)
   [Official 2.7 notice](https://sr.mihoyo.com/news/127241?nav=home&utmmedium=xr5ds)
2. The segmentation dictionary should protect all five strings from destructive
   splitting. Bullet suppression is semantic: **三月七**, **丹恒**, and the setting
   label **仙舟** have no useful ordinary-word gloss; **星穹列车** contributes the
   ordinary component **列车**; **奇物** can use the short plain gloss **奇异物品**.
   These choices apply the repository's layer rule rather than trying to derive a
   term from whichever wording happens to occur in one dialogue line. [Project context](../../CONTEXT.md)
3. The source set is intentionally conservative. It does not assert translations
   for terms whose official pages only establish a proper/game use, and it does not
   turn English labels (for example, “March 7th” or “Dan Heng”) into Chinese
   glossary entries.

## Source notes

- [HoYoverse/MiHoYo official product description](https://sr.mihoyo.com/terms/features) — canonical game title, “星穹列车”, and “奇物” system usage.
- [HoYoverse/MiHoYo official HSR world page](https://sr.mihoyo.com/main?nav=world) — character labels and descriptions for 三月七 and 丹恒; Astral Express world material.
- [HoYoverse/MiHoYo official 2.7 version notice](https://sr.mihoyo.com/news/127241?nav=home&utmmedium=xr5ds) — official Chinese usage of “仙舟『罗浮』”.
- [HoYoverse/MiHoYo official 3.8 notice](https://sr.mihoyo.com/news/161408) — official Chinese system usage of “奇物”.
