# KidsCamera ハードウェア

[主候補 SOC5.17](soc517/README.md) ｜ [旧版 SOC5.16](soc516/README.md) ｜ [旧版 SOC5.13](soc513/README.md)

## 廉価版（Luckfox Pico Pro）

[L3 A3・P3.2A2 の注文・組立ガイド](lite/l3-a3-p32a2/README.md) をご覧ください。短絡保護などの確認が残り、発注保留です。

## 高画質版（Raspberry Pi Zero 2 W）

**現行の設計候補は [Rev M と P2.6](p26/) です。EXPERIMENTAL。発注保留。** 電池接点のメーカー図と CAD で寸法と向きが一致しません。原本を再現できても製造・組立・通電には進めません。子どもが使える安全性は未確認です。

1. [Rev M の4部品と電池室](revM/) を確認します。前側 L_Front、一体背板 M_Rear、蓋 M_Door、透明導光部 K_Lens の4点が1組です。[revM/Print](revM/Print/) だけを参照してください。旧トレイは使いません。
2. [接点の不一致とオフライン検査](revM/CHECKS.md) で、図の視点・極性・検査の限界を確認します。試験片は本体4点に含みません。
3. [P2.6 の発注前確認](p26/) で接点・基板・電源の保留項目を読みます。**GPIO 5 V と Pi USB の同時給電は禁止です。**

[Rev L](revL/)・[Rev K](revK/)・[Rev J](revJ/)・[Rev E](revE/) の筐体は履歴用です。P2.5 は[旧基板](revJ/Power/)です。P2.6 の部品・製造データと混ぜないでください。公開版の実機書き込みは無効です。
