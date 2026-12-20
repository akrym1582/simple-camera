# PC での個体設定（experimental）

PC 側でオフラインの受け渡しファイルとラベルを作成する段階です。カメラ本体への取込み、無線起動、スマホの登録と失効、写真閲覧は未実装です。現在のイメージでは QR を読み取ってもサービスは起動しません。ツールはディスクの書込みやフォーマット、ネットワーク設定を行いません。指定したフォルダー内にファイルを作成します。

## 準備と実行

Windows PowerShell の例です。**ツールは Windows の保存先 ACL や同期設定を自動確認・変更しません。** 自分だけがアクセスできる非同期のローカル NTFS 親フォルダーを選んでください。Python 3.12 と、他の利用者が読めずクラウド同期・Git 管理の対象外である PC 側の親フォルダーを用意します。出力先の末尾のフォルダーは新規作成します。FAT のドライブ文字はエクスプローラーで再確認してください。下記の E は例です。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools/requirements-setup.txt
.\.venv\Scripts\python.exe tools/setup_camera.py provision --boot E:\ --out "$env:LOCALAPPDATA\KidsCam-01" --show-qr
```

`--show-qr` は任意です。Tk が使える PC で接続用 QR をローカル表示します。画面共有と録画を止めてください。出力は次の 4 点です。

| PC 内のファイル | 用途 |
|---|---|
| device.json | 再印刷と中断復旧に必要な秘密を含む控え |
| wifi-qr.png | Wi-Fi 接続用。印刷したラベルも鍵として管理 |
| camera-qr.png | 将来のローカル閲覧ページ用。接続先は http://192.168.4.1/ |
| camera-label.pdf | 2 種類の QR を用途別に並べた印刷用シート |

作成後は OS の安全な取り外しを行います。設定済みの媒体、コピーしたイメージ、控え、ラベルを公開・共有しないでください。端末のファイル履歴、印刷キューや同期先にも注意してください。

## 再印刷と鍵交換

再印刷には `label` を使います。PC の控えから同じ QR を生成し、FAT には触れません。再印刷だけでは設定は送信されません。

```powershell
.\.venv\Scripts\python.exe tools/setup_camera.py label --out "$env:LOCALAPPDATA\KidsCam-01"
```

交換は、将来の本体側で前回の設定が正常に取り込まれ、受け渡しファイルが削除された後の操作です。**本体が取り込んだ最後の世代の控え**を `--previous` に指定します。`--out` は新しいフォルダーです。中断記録が残る控えは交換元として拒否します。物理的に同じカメラの媒体と控えであることを確認してください。PC からは空の受け渡し領域だけで個体を識別できません。

```powershell
.\.venv\Scripts\python.exe tools/setup_camera.py rotate --boot E:\ --previous "$env:LOCALAPPDATA\KidsCam-01" --out "$env:LOCALAPPDATA\KidsCam-02"
```

`KIDSCAM.JSON` が残っている場合は未取込みとして、初回設定と交換をどちらも拒否します。交換のために手動で削除しないでください。本体側の取込みはまだ実装されていません。控えや印刷物の旧世代にも秘密が残ります。

## 中断時の復旧

同じ媒体と同じ控えで実行してください。初回設定の再開には `--previous` を付けません。交換の再開には元の交換時と同じ直前世代の控えを指定します。

```powershell
# 初回設定が中断した場合
.\.venv\Scripts\python.exe tools/setup_camera.py resume --boot E:\ --out "$env:LOCALAPPDATA\KidsCam-01"
# 交換が中断した場合
.\.venv\Scripts\python.exe tools/setup_camera.py resume --boot E:\ --previous "$env:LOCALAPPDATA\KidsCam-01" --out "$env:LOCALAPPDATA\KidsCam-02"
```

| 状態 | 対応 |
|---|---|
| PC の device.json は完成し、ラベル作成中など FAT 書込み前に中断 | PC の handoff.pending と控えが一致すれば `resume` でラベルを作り直し、同じ設定を送信します。先に `label` を実行しても再開できます。 |
| FAT の一時ファイルだけが残った | 控えに対応する一時名だけを `resume` で再書込みします。PC の中断記録は一時ファイルの同期・照合後、名前確定の前に取り除きます。 |
| FAT 上で既に確定済み | `resume` は控えに完全一致する場合のみ再確認します。別の設定に置き換えません。 |
| FAT の一時名も PC の中断記録もなく、確定ファイルもない | 完了済みの控えだけでは再送できません。再印刷には `label` を使います。 |
| 控えや中断記録が破損 | 自動復旧しません。未使用の個体で FAT への初回書込み前と確認できる場合のみ、新しい PC 出力先で `provision` をやり直します。 |
| 未知の一時名、異なる設定、世代が不明 | 媒体と控えを保全して中止します。中断記録や一時ファイルを手作業で作成・編集しないでください。 |

旧ツールの控えには中断記録がありません。旧ツールで FAT に一時ファイルを作る前に止まった場合も、記録のない控えだけで再送することはできません。

## 受け渡し仕様と制約

起動領域に固定版情報 `KIDSCAM.VER`、64 ビットカーネル指定、Image と Zero 2 W 用 DTB のヘッダーを要求します。誤指定を減らすための検査です。ファイル一式を複製した媒体の真贋や所有者までは判定できません。

`KIDSCAM.JSON` は正規化した JSON とその SHA256 を含みます。チェックサムは偶発的な破損を検出するもので、悪意ある差替えを認証できません。個体 ID は 128 ビット、SSID の末尾は 8 桁の 16 進数、鍵は英大小文字と数字から独立に選ぶ 20 文字です。乱数源は Python の secrets です。設定の作成中はマーカーを協調ロックし、PC 側の控えとラベルを先に保存します。FAT 側は同じディレクトリの一時ファイルに書込み、ファイル同期・読戻しを行ってから名前を確定します。

### 本体側に求める照合

`tools/setup_camera.py` の `validate_transition` は取込み条件の参照実装です。実際の本体は前回値を自身の保護された永続領域から読みます。FAT の情報や PC が示した値をそのまま前回値として信用してはいけません。

1. 未設定の個体は世代 1、previous が null、revoke_all が false の初回データだけを受け付けます。
2. 設定済みなら device が同一で、generation がちょうど 1 増え、previous が前の正規化ファイル全体（外側のチェックサム・末尾改行を含む）の SHA256 と一致し、SSID と鍵が両方変わり、revoke_all が true であることを求めます。再送・巻戻し・飛び級・別個体は拒否します。
3. 検証と永続化、旧登録・セッションの全失効を完了するまで AP は停止したままにします。本体での完了後にだけ受け渡しファイルを削除します。PC 操作だけでは失効は完了しません。

ハッシュと世代の照合は破損や取違えを検出するためのもので、送信者や媒体の認証にはなりません。正しい前回データを持つ者による偽造を防ぐ仕組みは含まれていません。

### ファイルシステムと試験範囲

- Windows では通常のドライブ直下を指定します。例えば `E:\` は絶対パスで、`E:` は拒否します。UNC、デバイスパス、ジャンクションは使えません。初回・交換ともに [os.rename](https://docs.python.org/3/library/os.html#os.rename) で FAT の既存名への上書きを防ぎます。ファイルが開かれている場合などは失敗し得ます。
- [FAT32 にはファイルごとの ACL がありません](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison)。Windows の PC 側はアクセス制限済みの NTFS 親フォルダーを選んでください。ツールは ACL を設定しません。FAT の設定は平文で、削除後も物理的な読取りへの保護は保証されません。
- Linux はマウント先の絶対パスを要求し、初回・交換ともに renameat2 の上書き禁止を使います。PC 側のフォルダーは 0700、ファイルは 0600 で作成します。ディレクトリも fsync します。Windows はファイルを同期しますが、ディレクトリ fsync は省略します。FAT の電源断耐性や取り外し後の永続性は未検証です。
- `python -m pip install -r tools/requirements-setup-test.txt` の後、`python tools/test_setup.py` で一時ディレクトリだけを使用します。試験専用の `--mock` は一時領域内でのみルート指定制限を緩めます。QR 復号試験は架空の入力専用です。Windows ランナーの一時ディレクトリは実 FAT の代用になりません。実カード、実スマホ、電源断、プリンターでの確認は未実施です。
