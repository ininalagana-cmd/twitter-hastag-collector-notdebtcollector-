# twitter-hastag-collector-notdebtcollector-
# Twitter Hashtag Collector

Mengumpulkan posting X/Twitter berdasarkan hashtag dalam rentang waktu luas,
diurutkan dari terlama ke terbaru, bisa dipisah liked / belum liked.

## Persiapan
1. Daftar di developer.x.com, beli kredit, lalu buat Bearer Token.
2. (Opsional) Unduh arsip data X kamu: Settings > Download an archive
   of your data. Ambil file like.js dari folder data.
3. Instal: pip install requests
4. Set token: export X_BEARER_TOKEN="tokenkamu"

## Cara pakai
python twitter_hashtag_collector.py --hashtag contoh \
  --start 2024-01-01 --end 2024-12-31 \
  --likes-file like.js --only unliked --out hasil.csv

Pilihan --only: all, liked, unliked.

## Catatan
Jangan pernah membagikan token kamu.
