# KidsCamera ハードウェア

**現行の設計候補は Rev M と P2.5 です。EXPERIMENTAL。発注保留。** 電池接点のメーカー図と CAD で寸法と向きが一致しません。原本を再現できても製造・組立・通電には進めません。子どもが使える安全性は未確認です。

1. [Rev M の4部品と電池室](revM/) を確認します。前側 L_Front、一体背板 M_Rear、蓋 M_Door、透明導光部 K_Lens の4点が1組です。[revM/Print](revM/Print/) だけを参照してください。旧トレイは使いません。
2. [接点の不一致とオフライン検査](revM/CHECKS.md) で、図の視点・極性・検査の限界を確認します。試験片は本体4点に含みません。
3. [共通 P2.5 の端子図と注意点](revJ/README.md#2-基板の表裏を見分ける) と [基板・MCU の検査](revJ/CHECKS.md) を参照します。J の旧電池トレイの説明は M に適用しません。**逆給電防止がないため GPIO 5 V と Pi USB の同時給電は禁止です。**

[Rev L](revL/)・[Rev K](revK/)・[Rev J](revJ/)・[Rev E](revE/) の筐体は履歴用です。P2.5 の共通資料は [revJ/Power](revJ/Power/) にだけ置いています。公開版の実機書き込みは無効です。
