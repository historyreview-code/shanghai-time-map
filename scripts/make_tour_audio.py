#!/usr/bin/env python3
"""生成导览配音: 从 index.html 提取 TOUR_STOPS 文案 -> edge-tts 合成 -> 逐条QA -> assets/audio/manifest.json
用法: python3 scripts/make_tour_audio.py [--rate +18%] [--voice zh-CN-YunjianNeural]
QA 铁律: 成功返回≠正确内容, 每段必须过 时长/体积/峰值音量 三关, 任何一段不过即非零退出。"""
import asyncio, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "audio"
VOICE = "zh-CN-YunjianNeural"
RATE = "+18%"

def stop_texts():
    """成对提取 TOUR_STOPS 的 title+text。
    铁律: 不能分别 findall 再 zip —— 全文里 title: 有 43 处(POI 22 + 批注 8 + 导览 12),
    曾因分开抓取导致每站配音开头念成对应序号的 POI 名称。"""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    pairs = re.findall(r'\{ year:[^{}]*?title:\s*"([^"]+)",\s*text:\s*"([^"]+)"', html)
    assert len(pairs) == 12, f"TOUR_STOPS 应为12站, 成对提取得 {len(pairs)} 段"
    return pairs

async def gen(idx, title, text):
    import edge_tts
    spoken = f"{title}。{text}"
    mp3 = OUT / f"tour-{idx:02d}.mp3"
    tts = edge_tts.Communicate(spoken, voice=VOICE, rate=RATE)
    await tts.save(str(mp3))
    return mp3, spoken

async def verify_content(idx, title, text):
    """内容验证: 从 TTS 返回的句级边界流拼出实际朗读文本, 确认开头确为本站标题
    (edge-tts 7.x 流块为 type/text 小写键, 非 audio 块是 SentenceBoundary)。"""
    import edge_tts
    spoken = f"{title}。{text}"
    tts = edge_tts.Communicate(spoken, voice=VOICE, rate=RATE)
    parts = []
    async for chunk in tts.stream():
        t = chunk.get("Type") or chunk.get("type")
        if t in ("WordBoundary", "SentenceBoundary"):
            parts.append(chunk.get("Text") or chunk.get("text") or "")
    actual = "".join(parts)
    return actual, actual.startswith(title[:8])

def qa(mp3):
    # 时长 + 音量三关
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "quiet", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(mp3)]).decode().strip())
    probe = subprocess.run(
        ["ffmpeg", "-i", str(mp3), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True)
    vol = {k: float(v) for k, v in re.findall(r"(mean_volume|max_volume): ([\-\d\.]+) dB", probe.stderr)}
    size = mp3.stat().st_size
    ok = dur > 4 and size > 20_000 and vol.get("max_volume", -99) > -50 and dur < 120
    return ok, dur, size, vol

async def main():
    OUT.mkdir(exist_ok=True)
    stops = stop_texts()
    print(f"共 {len(stops)} 站, 音色 {VOICE} rate={RATE}")
    for i, (title, text) in enumerate(stops, 1):
        mp3, spoken = await gen(i, title, text)
        ok, dur, size, vol = qa(mp3)
        actual, content_ok = await verify_content(i, title, text)
        flag = "✓" if (ok and content_ok) else "✗✗✗"
        print(f"{flag} tour-{i:02d}  {dur:5.1f}s  {size//1024:4d}KB  peak={vol.get('max_volume')}dB")
        if not content_ok:
            print(f"    内容不符! 实际读音开头: {actual}")
        if not (ok and content_ok):
            sys.exit(1)

    # 全部通过后写 manifest
    import hashlib
    man = {"voice": VOICE, "rate": RATE, "stops": []}
    for i in range(1, len(stops) + 1):
        mp3 = OUT / f"tour-{i:02d}.mp3"
        dur = float(subprocess.check_output(["ffprobe", "-v", "quiet",
            "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]).decode().strip())
        man["stops"].append({"file": mp3.name, "dur": round(dur, 2)})
    total = sum(s["dur"] for s in man["stops"])
    man["total"] = round(total, 1)
    digest = hashlib.sha256()
    for st in man["stops"]:
        digest.update((OUT / st["file"]).read_bytes())
    man["ver"] = digest.hexdigest()[:10]        # 内容哈希, 前端用作 ?v= 缓存失效参数
    (OUT / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"manifest 完成: 总长 {total/60:.1f} 分钟")

if __name__ == "__main__":
    asyncio.run(main())
