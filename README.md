# MIDI Video Tool (Mobile Web)

MIDIのノートタイミングに合わせて動画を編集し、音声なしのMP4を書き出すStreamlitアプリです。スマートフォン・タブレット・PCのブラウザで利用できます。

## 主な機能

- MIDIファイル（`.mid` / `.midi`）の読み込み
- MIDIトラック選択
- 動画（MP4 / MOV / AVI）の読み込み
- 左右反転：毎ノート交互 / 反転なし / 全ノート / ランダム
- 再生方法：ノートごとに動画を先頭へ戻す / 続けて再生
- 最後のノートの長さを1.0〜3.0倍に調整
- ランダム反転のシード指定
- MP4生成・ダウンロード

## ローカルで起動

Python 3.10〜3.12を推奨します。

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

表示されたURLをスマートフォンと同じWi-Fi内で開く場合は、次のように起動します。

```bash
streamlit run app.py --server.address 0.0.0.0
```

## インターネット上に公開する

1. このフォルダの内容を自分のGitHubリポジトリにアップロードします。
2. [Streamlit Community Cloud](https://share.streamlit.io/) にログインします。
3. GitHubリポジトリ、ブランチ、`app.py` を指定してDeployします。
4. 発行されたURLをスマートフォンで開きます。

公開URLを知っている人がアクセスできる設定になる場合があります。個人用として使う場合は、公開範囲や認証設定を確認してください。

## 注意

- 出力動画に音声は入りません。音声は別の編集アプリで合成してください。
- ホスティングサービスにはアップロード容量・メモリ・実行時間の制限があります。長尺・高解像度の動画では、ローカルPCや十分なリソースのサーバーを推奨します。
- 動画の処理中はブラウザを閉じずにお待ちください。
