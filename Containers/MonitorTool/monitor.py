import csv
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from pymongo import MongoClient


collections = ["files", "chunks", "candidates", "clones"]
interval = float(os.getenv("SAMPLE_SECONDS", "10"))
if interval <= 0:
    raise ValueError("SAMPLE_SECONDS must be positive")

out = Path(os.getenv("RESULTS_DIR", "/results"))
uri = os.getenv("MONGO_URI", "mongodb://dbstorage:27017/cloneDetector")
db = MongoClient(uri, tz_aware=True).get_default_database()
db.command("ping")

# Skip messages left over from an earlier run.
query = {"timestamp": {"$gte": datetime.now(timezone.utc)}}
stage = "waiting"
previous = None

stages = {
    "Database cleared.": "startup",
    "Storing files...": "files",
    "Identifying Clone Candidates...": "candidates",
    "Expanding Candidates...": "expansion",
    "Summary": "final",
}

with (
    (out / "samples.csv").open("x", newline="", buffering=1) as sf,
    (out / "events.csv").open("x", newline="", buffering=1) as ef,
):
    samples = csv.writer(sf)
    events = csv.writer(ef)

    samples.writerow([
        "timestamp_utc", "stage", *collections, "interval_s",
        "ms_per_chunk", "ms_per_clone", "candidates_removed_per_s",
        "mean_clone_lines",
    ])
    events.writerow(["timestamp_utc", "message"])

    # Compose can now start the detector.
    Path("/tmp/ready").touch()

    while True:
        changed = False
        for event in db.statusUpdates.find(query).sort("_id", 1):
            stamp = event["timestamp"].isoformat()
            message = event["message"]
            events.writerow([stamp, message])
            print(stamp, message)

            query = {"_id": {"$gt": event["_id"]}}
            changed = True
            if message.startswith("Storing chunks"):
                stage = "chunks"
            else:
                stage = stages.get(message, stage)

        if stage != "waiting":
            final = stage == "final"

            # Fast counts during the run, exact counts after expansion finishes.
            counts = {}
            for name in collections:
                if final:
                    counts[name] = db[name].count_documents({})
                else:
                    counts[name] = db[name].estimated_document_count()

            now = time.monotonic()
            stamp = datetime.now(timezone.utc).isoformat()
            dt = now - previous[0] if previous else None
            chunk_ms = clone_ms = removed = mean_lines = None

            # Only calculate rates when both samples belong to the same stage.
            if previous and not changed:
                old = previous[1]
                chunks = counts["chunks"] - old["chunks"]
                clones = counts["clones"] - old["clones"]

                if stage == "chunks" and chunks > 0:
                    chunk_ms = 1000 * dt / chunks

                if stage == "expansion":
                    removed = (old["candidates"] - counts["candidates"]) / dt
                    if clones > 0:
                        clone_ms = 1000 * dt / clones

            if final and counts["clones"]:
                # Count each clone once, even if it occurs in several files.
                total = 0
                for clone in db.clones.find({}, {"instances": 1}):
                    spans = [
                        i["endLine"] - i["startLine"] + 1
                        for i in clone["instances"]
                    ]
                    total += sum(spans) / len(spans)
                mean_lines = total / counts["clones"]

            samples.writerow([
                stamp, stage, *counts.values(), dt,
                chunk_ms, clone_ms, removed, mean_lines,
            ])
            print(stage, counts)

            if final:
                break
            previous = now, counts

        time.sleep(interval)