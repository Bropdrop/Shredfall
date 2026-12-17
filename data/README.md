# Public-domain historical input

**Credit** — U.S. National Archives and Records Administration, *Constitution of the United States*, Constitutional Convention, 1787, page 1 of 4. Digitization distributed via [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Constitution_Pg1of4_AC.jpg), file history entry dated **14 July 2011**, 19:19 UTC. The scan contains dense handwriting on parchment. All tears in experiments using this image are simulated.

**Rights** — The [National Archives high-resolution downloads page](https://www.archives.gov/founding-docs/downloads) explicitly states that its founding-document images are public domain, with credit requested. The Commons file record also marks this work as public domain and identifies the National Archives as the source. No restricted archival holdings are included.

**Bytes** — `constitution.jpg` is the unmodified historical JPEG revision, 3,121 × 3,778 pixels, RGB, 3,883,339 bytes. It is a digitization of a complete page. Neither pixel dimensions nor the JPEG resolution tag establishes the optical sampling density of a hypothetical torn-paper scan. The [current NARA download](https://www.archives.gov/files/founding-docs/downloads/Constitution_Pg1of4_AC.jpg) is a different 7,258 × 8,785 JPEG and will not reproduce this benchmark.

## Reproduce the source check

Run in this directory. The offline benchmark already includes the input. The following optional download checks the archived revision independently without overwriting the benchmark file.

```sh
set -eu
sha=9c159ca9863f52ad038805e43c9e68ec24961ba5d7ac07b47e235fd442b3de1a
printf '%s  constitution.jpg\n' "$sha" | sha256sum -c -
url='https://upload.wikimedia.org/wikipedia/commons/archive/c/c7/20161103065707%21Constitution_of_the_United_States_-_DPLA_-_9ca804144bd5965e992ae3528bc3c6a3_%28page_1%29.jpg'
curl -fsSL "$url" | sha256sum | grep -F "$sha"
```

The timestamp in the archive URL records when this edition was superseded. The hash binds the bytes even if upstream storage changes. Preserve this input separately from any generated scans. A simulated fragment references its own observed pixels after benchmark transformations.
