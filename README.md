# nuvio-release-years

A [Nuvio](https://nuvio.tv) collection of films and series by release date, with a folder for each year of the current decade and one for each decade before it, back to the 1960s. A scheduled workflow adds the new year each January. When a decade ends, its years are gathered into one folder.

Import this URL in Nuvio under Collections:

```
https://raw.githubusercontent.com/MrAlexJRoberts/nuvio-release-years/main/nuvio-collections.json
```

On the TV apps an import adds to the existing collections. The mobile app replaces them all with the imported file.

## Rows

Each folder opens as rows of TMDB titles released, or for series first aired, in that year or decade.

| Row | TMDB order |
| --- | --- |
| Popular Movies, Popular Series | Number of votes |
| Trending Movies, Trending Series | Current popularity score |
| Top Rated Movies, Top Rated Series | Average rating, with a minimum number of votes |
| Action & Adventure, Comedy, Horror, Sci-Fi & Fantasy Movies | Number of votes |

TMDB's own trending lists cannot be limited by date, so Trending uses the popularity score instead. News, soaps and talk shows are left out of the series rows. Rows without any titles are hidden by the TV apps, which mostly affects a year that has just started.

The rows, the first decade, the folder order and the collection's settings are in `config.json`. Pushing a change to it rebuilds the collection.

## Backdrops

The picture shown when a folder is focused is listed in `backdrops.json`. With a `TMDB_API_KEY` secret, the workflow finds one for every folder that has none. It takes the best rated of the 20 most voted films, or for the current year the most popular one, and skips pictures with a title on them or too bright for white lettering.

This year and last year are looked up again each month. To choose a picture yourself, change its `url`, and for those two years also add `"locked": true`. To have one looked up again, delete its entry.

## Tiles

The tiles are white lettering on a transparent background, drawn by `release_years/artwork.py`. On Apple TV they sit on Nuvio's glass tile. Use `python -m release_years build --redraw` after changing how they are drawn.

## Updating a Nuvio account

Nuvio does not fetch an imported URL again. After a change, either import it again or set these and the workflow updates the account after each build.

| Name | Kind | Value |
| --- | --- | --- |
| `NUVIO_EMAIL` | Secret | Account email |
| `NUVIO_PASSWORD` | Secret | Account password |
| `NUVIO_PROFILES` | Variable | Profile numbers separated by commas, `1` if not set |

The collection has to be imported in the app first. Only its year and decade folders are replaced. Other collections, extra folders and settings changed in the app are kept. Accounts on a self-hosted server are not covered by the workflow.

## Development

```
pip install -r requirements.txt
python -m release_years backdrops
python -m release_years build
python -m release_years sync --dry-run
python -m unittest discover -s tests
```

## Credits

This product uses the TMDB API but is not endorsed or certified by TMDB. Some backdrops come from Metahub. The lettering is set in [Outfit](https://github.com/Outfitio/Outfit-Fonts), under the SIL Open Font License.
