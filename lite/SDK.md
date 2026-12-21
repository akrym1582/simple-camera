# 廉価版の開発手順 ｜ PC 内のみ

[初心者ガイド](README.md)に戻る。以下は Linux x86_64 での再現用です。SD への書き込み、実機起動、ネットワーク設定、外部配信を行いません。SDK と生成物は作業用に限り、再配布しません。

## 対象を確認する

- [Luckfox Pro/Max](https://wiki.luckfox.com/Luckfox-Pico-Pro-Max)、[CSI 対応表](https://wiki.luckfox.com/Luckfox-Pico-Pro-Max/CSI-Camera)、[MIS5001](https://wiki.luckfox.com/MIS5001-5MP-Camera)を参照。LAN 付き Pro は RV1106G2、Cortex-A7 32 bit。Pro/Max 共通の SDK 設定から **SD_CARD / Buildroot** を使います。TF は microSD のことです。SPI NAND や Fastboot の設定は混ぜません。
- 固定した [SD 用ボード定義](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/cfg/BoardConfig_IPC/BoardConfig-SD_CARD-Buildroot-RV1106_Luckfox_Pico_Pro_Max-IPC.mk) の IQ は mis5001_CMK-OT2115-PC1_30IRC-F16.json。[DTSI](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/sysdrv/source/kernel/arch/arm/boot/dts/rv1106-luckfox-pico-pro-max-ipc.dtsi#L170-L186) は I²C 0x31、2レーン。レンズ実装と IQ の個体適合は未確認です。
- [センサードライバー](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/sysdrv/source/kernel/drivers/media/i2c/mis5001.c#L359-L370) は 2592 × 1944、10 bit Bayer、最大30 fps のモード。初期露出 0x40 はドライバーの設定値です。[RKIPC 設定](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/app/rkipc/rkipc/src/rv1106_ipc/rkipc-mis5001-500w.ini#L139-L172) は動画メインが全画素でも JPEG 既定は1920 × 1080、1 MiB、品質70です。露出とゲインは自動指定で、記載の 1/6 秒を固定の露光時間や安定待ち時間に使いません。

## SDK の取得とローカルビルド

[クロスコンパイル](https://wiki.luckfox.com/Luckfox-Pico-Pro-Max/Cross-Compile) と [Buildroot](https://wiki.luckfox.com/Luckfox-Pico-Pro-Max/Buildroot-Configuration) の手順は上流の参考です。次は lite ディレクトリで、ホスト試験の依存を用意した後に実行します。初回取得先は空の作業場所にします。

```sh
sudo apt-get install -y qemu-user device-tree-compiler bison flex libncurses-dev
export SDK="$HOME/luckfox-sdk-lite"
git clone --filter=blob:none --no-checkout https://github.com/LuckfoxTECH/luckfox-pico.git "$SDK"
git -C "$SDK" sparse-checkout set tools/linux/toolchain project/cfg/BoardConfig_IPC \
  project/app/component/third_libs/include/libjpeg9 \
  project/app/component/third_libs/lib/arm-rockchip830-linux-uclibcgnueabihf \
  sysdrv/source/kernel/arch/arm/boot/dts sysdrv/source/kernel/include/dt-bindings \
  sysdrv/source/kernel/include/uapi/linux sysdrv/tools/board/buildroot
git -C "$SDK" checkout --detach 824b817f889c2cbff1d48fcdb18ab494a68f69d1
python3 profile.py
sh check-rootfs.sh
make arm
LITECAM=./run-arm.sh python3 test.py
LITECAM=./run-arm.sh python3 test_transfer.py
sh stage.sh
```

- [profile.py](profile.py) は SDK 本体を変更せず build/profile に lite.mk、lite_defconfig、lite.dts と検査用 lite.dtb を作ります。dtc 1.7.2 で上流のアドレス・別名・接続グラフ等の警告13件が残ります。warnings.log を確認してください。TF の sdmmc、gmac、mis5001 が okay、下記の競合候補が無効なら次へ進みます。
- [check-rootfs.sh](check-rootfs.sh) は同梱 Buildroot 2023.02.6 の defconfig を展開し、ARM、Cortex-A7、外部ツールチェーン、V4L、共通ログイン無効を検査します。成功時は Buildroot config only: OK と表示されます。
- ARM は SDK 内の arm-rockchip830-linux-uclibcgnueabihf と libjpeg9 を使用。ELF32 ARM EABI5 hard-float、依存は libc.so.0 と libjpeg.so.9。QEMU はカメラの代わりに入力データを使う4試験と SSH 試験を実行し、障害注入2件はホスト限定です。stage.sh は初回だけ新しい build/stage にアプリとライブラリを置きます。再実行時は前の stage を退避します。
- **ここまでが確認済みの範囲です。** この部分取得では OS 全体を生成できません。今後、同一版の完全な SDK の作業コピーで lite.dts、lite_defconfig を対応するソースディレクトリに配置し、lite.mk を選択して build/stage の内容を rootfs に統合する必要があります。元の build.sh lunch の Pro/Max 標準選択だけでは今回の設定が入りません。起動用 DTB、IQ、カーネル、rootfs、最終イメージ、ログイン・待受サービスの検査が終わるまで書き込み不可です。

## 入力と停止の境界

[基板の端子表](../hardware/lite/l3-a3-p32a2/Board/Pins.csv) を [Pro/Max 専用表](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/cfg/BoardConfig_IPC/overlay/overlay-luckfox-config/usr/bin/luckfox-config#L112-L136) と照合します。

| 物理番号 | 信号 | 現在の扱い |
|---|---|---|
| 4 / 5 / 7 | GPIO1_C7 SHUT / C6 BUTTON / C4 WARN_N | [入力アダプター](inputs.c) は gpio1 のオフセット23・22・20のみ入力で要求。Low を有効と仮定。SHUT は J6 と GND のみで、プルアップ実装と起動時のレベル確認が必須 |
| 12 / 14 / 15 | GPIO1_C0 / C1 / C2 | 音と赤・緑。出力無効 |
| 27 | GPIO2_A3 OFF | 出力無効。解除極性・起動中の保持・保存完了前の遮断防止を要検証 |

DHT11 ノードを除去し、PWM2/4/5/8/10/11、UART4、SPI0、SDIO を無効化。特に C7 は DHT11 と PWM11_M1、C4 は PWM8_M1 との競合候補です。コンパイルした DTB の有効ノードの pinctrl-0 に対象7本を参照するグループがないことを検査します。標準の overlay-luckfox-config（起動時の設定再読込とカスタム DT 適用）、buildroot-init、buildroot-shadow の3種類を外しました。ブートローダーの選択、別経路の上書き、ドライバーによる GPIO 要求、実際のライン所有と電圧は未確認です。

[撮影処理](litecam.c) の 30 ms と2秒は試験用仮値です。起動時に押したままの入力は一度離すまで無視します。低電圧警告・電源長押し・終了通知で新規受付を止め、ディレクトリ同期まで行います。**OS 終了や電源遮断は行いません。** 撮影中は入力をポーリングできず、短い警告を見落とす可能性があります。モデル上の約38 msでは保存時間を保証できません。警告の保持、独立監視、転送停止、同期・アンマウント・停止の連携と電源余裕の実測が必要です。

## 実機統合の前提（現在は実行しない）

- [撮影アダプター](sensor.c) は自動起動しません。sensor モードは検証済みの写真ディレクトリ、映像ノード、GPIO チップを明示する設計です。ISP と自動露出・色制御は外部での準備が必要です。RKIPC と同時に同じデバイスを開きません。ノード番号は固定せず、MPLANE の単一平面 NV12、2592 × 1944、行幅2592、BT.601 限定レンジだけ受理します。未設定・異なる標準色域・タイムアウト時は保存しません。実際の対応形式、露出収束、画角、色、遅延は未確認です。
- 写真専用の書き込み可能な ext4 を想定します。上流の userdata は256 MiBで他の用途と共有し得ます。容量、マウントと権限を別途検査し、未マウント時は起動を止める構成が必要です。
- RJ45 は隔離 LAN の DHCP で割り当てられたアドレスを確認する計画です。USB 仮想 NIC の固定 IP は使いません。上流の共通パスワードは使わず、現構成では SSH サーバーも無効です。将来は個体固有のホスト鍵を別経路で照合し、専用の非特権 photo アカウントに公開鍵だけを許可します。シェル・転送機能・端末を禁止し、サーバー側の強制コマンドで専用写真領域に対する litecam export だけに限定します。未登録鍵や異なるホスト鍵での拒否を確認するまで公開しません。
- [PC 受信側](receive.py) はホスト、確認済み known_hosts、秘密鍵ファイル、新しい保存先を引数に取り、最新1枚を復号して寸法と転送終了を確認します。鍵・実写真はリポジトリ外に保管します。[自動試験](test_transfer.py) はローカルの socketpair でプロセス再起動後の原本と受信ファイルを SHA256 比較します。実機のネットワーク、カードの再起動耐性、認証サービスは未試験です。
