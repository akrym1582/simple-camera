# PC での個体設定（experimental）

PC 側でオフラインの受け渡しファイルとラベルを作成する段階です。カメラ本体への取込み、無線起動、スマホの登録と失効、写真閲覧は未実装です。現在のイメージでは QR を読み取ってもサービスは起動しません。ツールはディスクの書込みやフォーマット、ネットワーク設定を行いません。指定したフォルダー内にファイルを作成します。

## 準備と実行

Windows PowerShell の例です。Python 3.12 と、他の利用者が読めずクラウド同期・Git 管理の対象外である PC 側の親フォルダーを用意します。出力先の末尾のフォルダーは新規作成します。FAT のドライブ文字はエクスプローラーで再確認してください。下記の E は例です。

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

## 再実行と鍵の交換

```powershell
.\.venv\Scripts\python.exe tools/setup_camera.py label --out "$env:LOCALAPPDATA\KidsCam-01"
.\.venv\Scripts\python.exe tools/setup_camera.py rotate --boot E:\ --out "$env:LOCALAPPDATA\KidsCam-02"
.\.venv\Scripts\python.exe tools/setup_camera.py resume --boot E:\ --out "$env:LOCALAPPDATA\KidsCam-02"
```

- 初回は `provision` だけを使います。既存の設定や既存の PC 出力フォルダーがあれば止まります。再印刷は `label` で控えから生成し、FAT に触れません。
- `rotate` は有効な受け渡しファイルを読めるときに限り、同一個体の世代を進めて SSID と鍵を両方更新します。新しい PC 出力先を使ってください。古い控えと印刷物には以前の秘密が残ります。
- 書込みが中断した場合だけ、同じ媒体とその操作に使った控えを指定して `resume` を実行します。対応する一時名が残っていれば控えから再書込みします。確定済みで一致すれば再採番・再発行しません。PC コピー作成中など FAT への書込み開始前に止まり、以前の設定に変更も一時ファイルもない場合は、元の操作を新しい出力先でやり直してください。
- 不明な一時名、別個体の控え、破損した確定ファイル、古い世代への巻戻しは拒否します。自動削除や初期化は行いません。対応が確認できない場合は媒体を保全して使用を中止してください。

## 受け渡し仕様と制約

起動領域に固定版情報 `KIDSCAM.VER`、64 ビットカーネル指定、Image と Zero 2 W 用 DTB のヘッダーを要求します。誤指定を減らすための検査です。ファイル一式を複製した媒体の真贋や所有者までは判定できません。

`KIDSCAM.JSON` は正規化した JSON とその SHA256 を含みます。チェックサムは偶発的な破損を検出するもので、悪意ある差替えを認証できません。個体 ID は 128 ビット、SSID の末尾は 8 桁の 16 進数、鍵は英大小文字と数字から独立に選ぶ 20 文字です。乱数源は Python の secrets です。設定の作成中はマーカーを協調ロックし、PC 側の控えとラベルを先に保存します。FAT 側は同じディレクトリの一時ファイルに書込み、ファイル同期・読戻しを行ってから名前を確定します。

将来の本体側は初回以外に個体 ID、直前世代のダイジェスト、世代の連続性、交換時の `revoke_all` を検証し、旧登録・セッションを失効させてから新しい鍵で接続を許可する必要があります。不完全な移行時は AP を停止したままにします。PC 側の交換だけでは失効は完了しません。本体への移行後に FAT の受け渡しファイルを削除した個体の交換方法は別途実装します。

### ファイルシステムと試験範囲

- Windows では通常のドライブ直下を指定します。例えば `E:\` は絶対パスで、`E:` は拒否します。UNC、デバイスパス、ジャンクションは使えません。初回は [os.rename](https://docs.python.org/3/library/os.html#os.rename) で既存名への上書きを防ぎ、交換時だけ os.replace を使います。ファイルが開かれている場合などは失敗し得ます。
- [FAT32 にはファイルごとの ACL がありません](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison)。Windows の PC 側はアクセス制限済みの NTFS 親フォルダーを選んでください。ツールは ACL を設定しません。FAT の設定は平文で、削除後も物理的な読取りへの保護は保証されません。
- Linux はマウント先の絶対パスを要求し、初回は renameat2 の上書き禁止を使います。PC 側のフォルダーは 0700、ファイルは 0600 で作成します。ディレクトリも fsync します。Windows はファイルを同期しますが、ディレクトリ fsync は省略します。FAT の電源断耐性や取り外し後の永続性は未検証です。
- `python -m pip install -r tools/requirements-setup-test.txt` の後、`python tools/test_setup.py` で一時ディレクトリだけを使用します。試験専用の `--mock` は一時領域内でのみルート指定制限を緩めます。QR 復号試験は架空の入力専用です。Windows ランナーの一時ディレクトリは実 FAT の代用になりません。実カード、実スマホ、電源断、プリンターでの確認は未実施です。
