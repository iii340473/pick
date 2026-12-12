# PICK image sourcing and release checks

- The root image-map is a bundled seed, not the latest gallery audit. Use the most recent successful PICK-image-index workflow artifact for reporting. The first verified audit fallback is GitHub Actions run 48989446973. The build restores it when the Actions cache is empty.
- Add checked portraits to `curated-portraits.json` using exact original library keys. Open the Commons file page, check the depicted subject and attribution, and download-test the supported image URL before adding it. Record creator, license name and URL, and the file page, not the image search result.
- A successful network response is not a rights review. Do not classify MusicBrainz/Cover Art Archive covers or anime promotional artwork as openly licensed merely because a link is reachable. Keep such links as discovery candidates until a reuse basis is confirmed. If no cleared image exists, keep the fallback labeled and do not count it as a verified portrait, cover or poster.
- File names, creator and license are tracked separately from the HTTP audit. Track mapped images, decodable/valid responses, and rights review independently. This portrait batch does not authorize a production deploy.
- Test offline using the previous audit image map and `python -m unittest discover -s tools -p 'test_curated_portraits.py'`.
