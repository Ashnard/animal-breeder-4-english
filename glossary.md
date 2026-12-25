# Spanish terminology and style

Neutral Latin American Spanish. Avoid words that belong to one country (no *coraje* for anger, *padre*, *chévere*, *vale*). Plural "you" is always *ustedes*; there is no *vosotros* or *vos*. With *usted*, avoid *le* as a direct object ("Su Majestad le pide que venga", not "le llama"). Animal species use the names in `species.tsv`.

## Punctuation and symbols

- Open with `¡` and `¿`. Mixed cries are `¡¿…?!`. The ellipsis is `...`.
- Laughter is `Ja, ja` (open), `Ji, ji` (giggle), `Jo, jo` (the Queen) and `Je, je` (sheepish).
- Keep the game's ♡ and ☆ wherever the Japanese has them. Leave out the sweat drop 💦.
- Stage directions go in parentheses: `(sonríe)`, `(snif)`.

## Who says what

| Character | Voice |
|---|---|
| Player | *tú* with friends and Bushim, *usted* with the Queen |
| Bushim | *usted* to everyone except his sister; polite and flustered |
| Rolan | *tú*, haughty and old-fashioned; *usted* to Bushim in public |
| Mim | ornate *usted* with stretched final vowels (`servirleee`) |
| The Queen | *tú*, warm and formal |
| Arlin, Fizz, Lume, Ganbaru, Rou | *tú*, casual |
| Audition host | *usted* to the player, *tú* to the crowd's favourites |
| Nurse | *tú* to the child, *usted* to Bushim |

## Gender

The player may be a girl or a boy. Use the word pairs in `controls.json` (`{A0nn}`), written `<o>`, `<el>` and so on in the batch files, or a neutral sentence. A pet has no known gender, so avoid adjectives that agree with its name. Rolan and Lume are girls; Ganbaru, Rou and Bushim are boys. Love is written as female and Rototona and Dance as male.

## Characters and places

Arlin, Bushim, Mim, Fizz, Lume, Rolan, Ganbaru, Rou, Dance, Rototona and Love keep the names of the English version. アニマニア is Animania and 女王陛下 is Su Majestad (Majestad when spoken to).

## Game terms

| Japanese | Spanish |
|---|---|
| アニマル | Animal |
| ブリーダー | criador / criadora |
| ブリーダーレベル | nivel de cría |
| オーディション | Audición |
| あにまにあ大ずかん | Enciclopedia Animal (menu: Guía) |
| ランキング | Ranking |
| いくせい | Criar |
| アイテム / おやつ | Ítems / bocadillos |
| くんれん・あそぶ・やすむ | Entrenar, Jugar, Descanso |
| ランニング・きんトレ・べんきょう・トリミング | Correr, Pesas, Estudiar, Peinar |
| ハードル・きのぼり・つみき・バスタイム | Vallas, Trepar, Bloques, Baño |
| たいそう・たまのせ・おえかき・エアロビ | Gimnasia, Pelota, Dibujar, Aeróbics |
| しかる・あまやかす・はげます・ほうにん | Regañar, Mimar, Animar, Ignorar |
| やさい・さかな・にく・キャンディ・ミルク | Verdura, Pez, Carne, Dulce, Leche ("Pescado" does not fit the menu's tiles) |
| 体力 / たいりょく | Vigor |
| ハート | Cariño |
| ようし・すばやさ・ちから・かしこさ | Belleza, Rapidez, Fuerza, Ingenio |
| ベイビー・こども・わかもの・おとな・年より | Bebé, Niño, Joven, Adulto, Mayor |
| げんき・けんこう・おつかれ・かろう・びょうき | Animado, Sano, Cansado, Agotado, Enfermo |
| グランプリ | Gran Premio |
| たいしょう | Primer Premio |
| とくべつしょう | Premio Especial |
| さんかしょう | Participación |
| かわいいしぐさ | monada (data sheet: Encantos) |
| せいかく・とくぎ | Carácter, Talento |
| しつけ | disciplina |
| がったい・こうかん | fusión / fusionar, cambio / cambiar |
| せきがいせんつうしん | infrarrojo |
| いのちのつえ | Báculo de la Vida |
| おしろ・まち・ぼくじょう・みせ | castillo, pueblo, rancho, tienda |
| あにまるいちば | Mercado Animal |
| ゴールド | oro, `G` |
| きけん | abandono |

Jobs: Enfermera, Policía, Modista, Cuentista, Explorador, Luchador, Estrella de circo, Ídolo juvenil, Sismólogo, Fotógrafo, Piloto, Futbolista, Comediante, Modelo, Astronauta, Artista, Atleta olímpico, Estrella de cine. A job or illness is printed from an 80-pixel buffer with no room for more.

Encyclopedia entries open with `Nombre (familia)` and `Vive en …`; when both do not fit, the family is left out.

## Text commands

Preserve every `{XXXX}` control token except `{E000}` and `{A0nn}`. `{E000}` is a line break; `tools/batches.py fit` places it. The mode buttons on the naming screen read Hira and Kana.
