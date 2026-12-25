# Animal Breeder 4 · Traducción al español latinoamericano

Traducción no oficial, hecha por fans, de *Animal Breeder 4* para Game Boy Color. La versión actual es la **v1.0-rc1** en español, una versión candidata. La versión en inglés está en la rama [master](https://github.com/Ashnard/animal-breeder-4-english/tree/master).

## Capturas de pantalla

![Pantalla de título](docs/images/title.png)

| | | |
|:---:|:---:|:---:|
| ![Menú del rancho](docs/images/ranch.png) | ![La tienda de Arlin](docs/images/shop.png) | ![Mapa del pueblo](docs/images/town.png) |
| ![Enciclopedia Animal](docs/images/encyclopedia.png) | ![Hoja de datos del Animal](docs/images/data-sheet.png) | ![Encuentro con Mim en el castillo](docs/images/castle.png) |

## Cómo aplicar el parche

Necesitas tu propia copia limpia del juego japonés. Aquí no se incluye ninguna ROM.

1. Descarga el zip en español desde [Releases](https://github.com/Ashnard/animal-breeder-4-english/releases) y descomprímelo para obtener `Animal_Breeder_4_ES_v1.0-rc1.bps`.
2. Abre [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) en tu navegador, o usa [Flips](https://github.com/Alcaro/Flips) en tu computadora.
3. Elige tu ROM japonesa como archivo original y el `.bps` como parche.
4. Aplica el parche y guarda el nuevo archivo `.gbc`.
5. Abre el archivo nuevo en un emulador de Game Boy Color. Empieza desde cero: no cargues un savestate de otra versión.

Si el programa avisa que la suma de verificación no coincide, tu ROM no es la versión japonesa limpia. Compárala con estos valores:

| | Original japonés | Con el parche v1.0-rc1 |
|---|---|---|
| Tamaño | 4,194,304 bytes | 4,194,304 bytes |
| CRC32 | `83D838C3` | `0E26F8F9` |
| MD5 | `22D11B8D9670FB9B4CA84368F0F50CEE` | `8E37A89BB6BA844E4EBF6C9B718B26B2` |
| SHA-1 | `2f7854cfc227ecc395551ea4c0b62256f0757514` | `60088a0e80658f85f9468c3ccf9a49d5579970db` |

Al escribir tu nombre, pulsa Start para ir a OK y Select para cambiar entre letras latinas, hiragana y katakana. El teclado incluye la ñ, pero no tiene vocales con acento.

## Problemas conocidos

- Las audiciones, los concursos, los exámenes, las enfermedades y los finales están traducidos, pero nadie los ha jugado de principio a fin en español.
- Solo se probó en el emulador SameBoy, no en una consola real ni en flashcarts.
- No uses partidas guardadas de la versión en inglés: los nombres de los Animales pueden verse mal.

## Créditos

El juego original pertenece a sus dueños. Este proyecto de fans no está afiliado a ellos ni cuenta con su respaldo. Las correcciones son bienvenidas.

Las letras en español se dibujaron para este proyecto. Los kana, ♡ y ☆ usan la fuente del juego.

Para crear el parche por tu cuenta, consulta las [notas de desarrollo](docs/development.md) (en inglés).

<sub>Aviso sobre IA: la traducción, los gráficos redibujados, las herramientas y las pruebas se hicieron con ayuda de IA.</sub>
