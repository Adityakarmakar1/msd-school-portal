# MSD Public School Portal — Web Preview (demo)

Static visual preview of the MSD Portal Android demo slice, for showing the school.
All people, marks, fees and notices are **synthetic demo data**. Sign-in checks
nothing; online payment is disabled pending a school-approved gateway.

## Deploy on Render (free static site, ~5 minutes)

1. Create a new GitHub repository, e.g. `msd-portal-preview`.
2. Upload the **contents of this folder** (`index.html`, `assets/`, `render.yaml`)
   to the repo root: **Add file → Upload files**, drag everything in, commit.
3. On Render: **New + → Blueprint**, connect the repo. Render reads
   `render.yaml` and creates the static site `msd-portal-preview`.
   (Or **New + → Static Site**, pick the repo, leave build command empty and
   publish directory as `.`.)
4. No environment variables, no secrets, no database needed.
5. When the deploy finishes, the live link looks like
   `https://msd-portal-preview.onrender.com` (Render may add a suffix).

Static sites on Render do not sleep, so the link opens instantly for the school.
