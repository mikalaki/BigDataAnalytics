# Big Data Analytics

Coursework for **PA2577 Applied Cloud Computing and Big Data** at Blekinge Institute of Technology. The experiments use Java source files from the Qualitas Corpus to study how a code clone detector behaves as the amount of data grows.

The starter code and exercises come from the [original course repository](https://github.com/mickesv/BigDataAnalytics). The [course guide](Documentation/Big-Data-Analytics.pdf) includes the instructions for setting up the corpus.

## Assignment 2 — Working with a Stream of Data

The task was to complete a clone detector, test it on two supplied Java files, and run it on the full corpus. The experiment addressed three questions. Could the consumer process every file? How could it reduce the number of chunk comparisons? How did the time per file change as more files were processed?

The [generator](Containers/CodeStreamGenerator/) sends one Java file at a time to the [Node.js consumer](Containers/CodeStreamConsumer/). I completed the matching in [CloneDetector.js](Containers/CodeStreamConsumer/src/CloneDetector.js). It compares overlapping chunks of source lines with earlier files, joins consecutive matches into longer fragments, and groups the locations where each fragment occurs. I also added a timing page and CSV output to record processing time, matching time and JavaScript heap usage for each file.

### What happened during the run

- **Validation.** The detector reported four clones in the supplied A.java and B.java test. I checked the contents and line numbers of all four against the source files.
- **Corpus coverage.** The successful run processed all **163,589 corpus files** in about **7 hours and 33 minutes**, with two additional CSV records for the test files. Getting there required a multipart parser per request and a small shell fix. Quoting the path passed to `sendFile` included 614 files that an earlier run had missed because their paths contained spaces.

### How processing time and memory changed

![Total and matching times per file and per line across the corpus](analysis/assignment-2/figures/processing_time.png)

The first 10,000 files averaged **6 ms per file** and the last 10,000 averaged **226 ms**, even though both groups averaged about 210 lines. The grey points show individual files. The two curves show 1,000-file averages for total time and for matching plus clone storage. They nearly overlap, and both rise even after dividing each file’s time by its line count.

![Used and allocated JavaScript heap as the number of processed files grows](analysis/assignment-2/figures/heap_usage.png)

Used JavaScript heap grew from **8 MiB to about 1.6 GiB**. There are repeated dips, but the overall increase is consistent with the consumer keeping previous files, clone results and timing records in memory.

### Conclusion and next step

The laptop processed the full corpus once the upload and file path issues were fixed. As the run progressed, even a short file could take longer because the detector had more stored chunks to search. The next improvement I would test is an index of chunk hashes: look up chunks with the same hash, then compare their lines to confirm a match. Running both versions on the same files in the same order would show how much time the index saves and how much memory it costs.

### Run the detector

With the `QualitasCorpus-20130901r` distribution already installed in the Docker volume `qc-volume`, run these commands from the repository root:

```bash
docker build -t csgenerator Containers/CodeStreamGenerator
docker build -t csconsumer Containers/CodeStreamConsumer
docker compose -f stream-of-code.yaml up
```

The supplied configuration sends A.java and B.java first and then continues through the corpus. Open [the clone results](http://localhost:8080/) or [the timing page](http://localhost:8080/timers) while the consumer is running. Each run writes a timestamped CSV to `results/` on the host.

### Reproduce the figures

Open [code_stream_analysis.ipynb](analysis/assignment-2/code_stream_analysis.ipynb) in Jupyter with pandas and Matplotlib installed. Run it from its own directory. To reproduce the report, place the successful run's CSV at `analysis/assignment-2/data/timings-1795311967844.csv`. To analyse another run, change `CSV_PATH` in the first code cell.

The notebook produces the timing and heap figures as PNG and PDF in `figures/` beside the notebook. The timing figure shows individual files and 1,000-file moving averages, with separate panels for milliseconds per file and milliseconds per line.
