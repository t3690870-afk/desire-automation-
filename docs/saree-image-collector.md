# Saree Image Collector

This is a separate, manual-only image collection workflow. It does not edit, invoke, or publish through the existing Instagram Feed Automation.

## What it does
- Searches Pexels and/or Pixabay for saree fashion photography.
- Selects four distinct portrait-oriented images where available.
- Downloads them and saves a `sources.json` credit/attribution manifest.
- Uploads the images as a GitHub Actions artifact for review.

It does **not** automatically publish to Instagram. Review every image and its current provider licence before posting, especially for commercial use.

## Setup
In GitHub: **Settings → Secrets and variables → Actions → New repository secret**.
Add at least one:
- `PEXELS_API_KEY` — API key from https://www.pexels.com/api/
- `PIXABAY_API_KEY` — API key from https://pixabay.com/api/docs/

Then open **Actions → Saree Image Collector (separate) → Run workflow**.
Download the `saree-fashion-images` artifact from the completed run.
