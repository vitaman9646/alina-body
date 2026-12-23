import os, glob, datetime
os.chdir("/home/hermes/alina-body/content")
logs = ["gen_post_alina.log", "gen_post_vitaliy.log", "trend_pipeline_alina.log",
        "curate_channel.log", "reddit_trend_alina.log", "threads_trend_alina.log",
        "reply_comments.log", "post_matrix.log"]
for f in logs:
    if not os.path.exists(f):
        print(f"{f}: НЕТ")
        continue
    lines = open(f, errors="ignore").read().strip().splitlines()
    if not lines:
        print(f"{f}: пустой")
        continue
    last = lines[-1]
    mtime = datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%m-%d %H:%M")
    print(f"\n=== {f} (изменён {mtime}, {len(lines)} строк) ===")
    for l in lines[-2:]:
        print("  ", l[:200])
