from __future__ import annotations

import math
import os
import random
import tempfile
from pathlib import Path

import cv2
import pretty_midi
import streamlit as st

st.set_page_config(
    page_title="MIDI Video Tool",
    page_icon="🎬",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container {max-width: 760px; padding-top: 1.5rem; padding-bottom: 3rem;}
      div.stButton > button, div.stDownloadButton > button {width: 100%; min-height: 3rem; font-weight: 650;}
      [data-testid="stFileUploader"] {border-radius: 14px;}
      h1 {letter-spacing: -0.04em;}
      .hint {color: var(--text-color); opacity: .72; font-size: .92rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🎬 MIDI Video Tool")
st.caption("MIDIのノートタイミングに合わせて、動画をつなぎ合わせます。")
st.info("生成される動画に音声は含まれません。完成したMP4に音声を別途合成してください。", icon="ℹ️")

with st.container(border=True):
    st.subheader("1. MIDIファイル")
    midi_file = st.file_uploader("MIDIを選択", type=["mid", "midi"], key="midi")

midi_obj = None
track_index = None
notes = []
if midi_file is not None:
    try:
        midi_obj = pretty_midi.PrettyMIDI(midi_file)
        tracks = [inst for inst in midi_obj.instruments if inst.notes]
        if not tracks:
            st.error("このMIDIにはノートが含まれていません。")
        else:
            # Keep original instrument indexes for clear track selection.
            track_options = [i for i, inst in enumerate(midi_obj.instruments) if inst.notes]
            labels = {
                i: f"{i}: {midi_obj.instruments[i].name or '名前なし'}  ·  {len(midi_obj.instruments[i].notes)} notes"
                for i in track_options
            }
            st.subheader("2. 使用するトラック")
            track_index = st.selectbox(
                "トラックを選択",
                track_options,
                format_func=lambda i: labels[i],
            )
            notes = sorted(midi_obj.instruments[track_index].notes, key=lambda n: (n.start, n.pitch))
            st.caption(f"選択中：{len(notes):,} ノート")
    except Exception as exc:
        st.error(f"MIDIを読み込めませんでした: {exc}")

with st.container(border=True):
    st.subheader("3. 元動画")
    video_file = st.file_uploader("動画を選択", type=["mp4", "mov", "avi"], key="video")
    if video_file is not None:
        st.video(video_file)

st.subheader("4. 生成設定")
flip_mode = st.selectbox(
    "左右反転",
    ["毎ノート交互に反転", "反転しない", "全ノート反転", "ランダム反転"],
    help="交互は2音目、4音目…を反転します。",
)
play_mode = st.radio(
    "映像の再生方法",
    ["1音ごとに映像を繰り返す", "映像を終わるまで再生する"],
    help="1音ごと：各ノートの開始で動画を先頭に戻します。続けて：動画を先頭に戻さず再生します。",
)
last_multiplier = st.slider(
    "最後のノートの長さ",
    min_value=1.0,
    max_value=3.0,
    value=1.5,
    step=0.1,
    help="最後のノートだけ、MIDI上のノート長にこの倍率を掛けます。",
)
random_seed = st.number_input("ランダム反転のシード（同じ値なら同じ結果）", min_value=0, max_value=999999, value=42, step=1)


def render_video(video_bytes: bytes, midi_notes, mode: str, playback: str, last_scale: float, seed: int):
    input_path = output_path = None
    cap = None
    writer = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as src:
            src.write(video_bytes)
            input_path = src.name
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            raise RuntimeError("動画を開けませんでした。MP4形式の動画をお試しください。")

        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        source_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not fps or not math.isfinite(fps) or fps <= 0 or width <= 0 or height <= 0 or source_count <= 0:
            raise RuntimeError("動画のFPS・解像度・フレーム数を取得できませんでした。")

        # Cache only the final frame, not the entire video: this keeps memory use
        # manageable for long clips on a hosted server.
        cap.set(cv2.CAP_PROP_POS_FRAMES, source_count - 1)
        ok, last_frame = cap.read()
        if not ok or last_frame is None:
            raise RuntimeError("動画から最終フレームを読み込めませんでした。")
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        durations = []
        fractional_carry = 0.0
        for idx, note in enumerate(midi_notes):
            if idx < len(midi_notes) - 1:
                duration = max(0.0, midi_notes[idx + 1].start - note.start)
            else:
                duration = max(0.0, note.end - note.start) * last_scale
            exact = duration * fps + fractional_carry
            frame_count = max(0, int(exact))
            fractional_carry = exact - int(exact)
            durations.append(frame_count)

        rng = random.Random(seed)
        flip_flags = []
        for idx in range(len(midi_notes)):
            if mode == "反転しない":
                flip_flags.append(False)
            elif mode == "全ノート反転":
                flip_flags.append(True)
            elif mode == "毎ノート交互に反転":
                flip_flags.append(idx % 2 == 1)
            else:
                flip_flags.append(rng.choice([True, False]))

        fd, output_path = tempfile.mkstemp(suffix=".mp4")
        os.close(fd)
        writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
        if not writer.isOpened():
            raise RuntimeError("MP4を書き出せませんでした。別の動画でお試しください。")

        progress = st.progress(0, text="動画を生成しています…")
        total_output = max(1, sum(durations))
        written = 0
        source_index = 0
        repeat_each = playback == "1音ごとに映像を繰り返す"
        for note_idx, count in enumerate(durations):
            if repeat_each:
                source_index = 0
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            for _ in range(count):
                if source_index < source_count:
                    ok, frame = cap.read()
                    if not ok:
                        frame = last_frame
                        source_index = source_count
                else:
                    frame = last_frame
                if flip_flags[note_idx]:
                    frame = cv2.flip(frame, 1)
                writer.write(frame)
                source_index += 1
                written += 1
                if written % max(1, int(fps)) == 0 or written == total_output:
                    progress.progress(min(1.0, written / total_output), text=f"動画を生成しています… {written:,} / {total_output:,} frames")
        writer.release()
        writer = None
        progress.empty()
        with open(output_path, "rb") as f:
            result = f.read()
        if not result:
            raise RuntimeError("動画ファイルが空でした。")
        return result, fps, width, height, written
    finally:
        if cap is not None:
            cap.release()
        if writer is not None:
            writer.release()
        for path in (input_path, output_path):
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

can_generate = midi_file is not None and video_file is not None and bool(notes)
if st.button("動画を生成", type="primary", disabled=not can_generate):
    try:
        with st.spinner("動画を準備しています…"):
            output_bytes, out_fps, out_w, out_h, frame_total = render_video(
                video_file.getvalue(), notes, flip_mode, play_mode, last_multiplier, int(random_seed)
            )
        st.session_state["generated_video"] = output_bytes
        st.session_state["generated_name"] = "midi_video_output.mp4"
        st.success(f"生成完了！ {out_w} × {out_h} / {out_fps:.2f} FPS / {frame_total:,} frames")
    except Exception as exc:
        st.error(f"生成に失敗しました: {exc}")

if st.session_state.get("generated_video"):
    st.divider()
    st.subheader("5. 完成")
    st.video(st.session_state["generated_video"])
    st.download_button(
        "⬇️ MP4をスマホに保存",
        data=st.session_state["generated_video"],
        file_name=st.session_state.get("generated_name", "midi_video_output.mp4"),
        mime="video/mp4",
        type="primary",
    )

st.divider()
st.caption("スマホのブラウザで利用できます。大きな動画は、公開先サービスのアップロード容量・実行時間制限に注意してください。")
