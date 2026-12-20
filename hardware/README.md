# KidsCamera ハードウェア

**EXPERIMENTAL。現行の筐体候補は Rev L、基板候補は P2.5 です。** 実機での安全確認は済んでいません。注文、製造、通電、書き込みは保留中です。

**前側は L_Front.stl のみ**です。残り4点は原本でも K_ で始まります。5点とも [revL/Print](revL/Print/) 内で揃えます。

1. [Rev L の分解図と部品の見分け方](revL/) で、ケース4点、透明導光部、試験片を区別します。
2. [共通の P2.5 基板ガイド](revJ/README.md#2-基板の表裏を見分ける) で、裏面ソケット、配線7本、給電禁止事項を確認します。**逆給電防止がないため、GPIO 5 V と Pi USB の同時給電は禁止です。**
3. [筐体の検査](revL/CHECKS.md) と [基板・MCU のオフライン検査](revJ/CHECKS.md) は PC 上で行えます。

[Rev K](revK/)、[Rev J](revJ/)、[Rev E](revE/) の筐体は履歴用です。版をまたいでケース部品を混ぜないでください。J・K・L で共通の基板資料は [revJ/Power](revJ/Power/) に一式だけ置いています。
