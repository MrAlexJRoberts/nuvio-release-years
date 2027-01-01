# nuvio-release-years

A [Nuvio](https://nuvio.tv) collection with a folder for every decade from the 1960s onwards. A scheduled workflow adds the 2030s when they start.

Import this URL in Nuvio under Collections:

```
https://raw.githubusercontent.com/MrAlexJRoberts/nuvio-release-years/main/nuvio-collections.json
```

On the TV apps an import adds to the existing collections. The mobile app replaces them all with the imported file.

## Rows

Each folder opens as rows of TMDB titles released, or for series first aired, in that decade. The current decade's folder covers all ten years, so new releases appear without another import.

| Row | TMDB order |
| --- | --- |
| Popular Movies, Popular Series | Number of votes |
| Trending Movies, Trending Series | Current popularity score |
| Top Rated Movies, Top Rated Series | Average rating, with a minimum number of votes |
| Action & Adventure, Comedy, Horror, Sci-Fi & Fantasy Movies | Number of votes |

TMDB's own trending lists cannot be limited by date, so Trending uses the popularity score instead. News, soaps and talk shows are left out of the series rows.

The rows, the first decade, the folder order and the collection's settings are in `config.json`. Pushing a change to it rebuilds the collection.

## Images

The tiles are white lettering on a transparent background, drawn by `release_years/artwork.py`. On Apple TV they sit on Nuvio's glass tile. Use `python -m release_years build --redraw` after changing how they are drawn.

With a `TMDB_API_KEY` secret, each folder also gets a full-screen backdrop from the best known film of the decade. The choices are stored in `backdrops.json` and can be edited there.

## Updating a Nuvio account

Nuvio does not fetch an imported URL again. After a change, either import it again or set these and the workflow updates the account after each build.

| Name | Kind | Value |
| --- | --- | --- |
| `NUVIO_EMAIL` | Secret | Account email |
| `NUVIO_PASSWORD` | Secret | Account password |
| `NUVIO_PROFILES` | Variable | Profile numbers separated by commas, `1` if not set |

The collection has to be imported in the app first. Only its decade folders are replaced. Other collections, extra folders and settings changed in the app are kept. Accounts on a self-hosted server are not covered by the workflow.

## Development

```
pip install -r requirements.txt
python -m release_years build
python -m release_years sync --dry-run
python -m unittest discover -s tests
```

## Credits

This product uses the TMDB API but is not endorsed or certified by TMDB. The lettering is set in [Outfit](https://github.com/Outfitio/Outfit-Fonts), under the SIL Open Font License.
