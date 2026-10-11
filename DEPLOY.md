# Putting Syllentra online (laptop, PC and phone)

Syllentra runs on Streamlit Community Cloud (free) and keeps each profile's data in a free
Supabase database. The repo stays private, so the app is private too: only people you invite can open it,
and then each person signs in to their own Syllentra profile with a name and password.

Setup takes about 15 minutes, once.

## 1. Create the database (Supabase)

1. Go to https://supabase.com, sign up (GitHub sign-in is fine), and create a new project.
   Pick any name and region; save the database password somewhere (the app doesn't need it).
2. Open **SQL Editor**, paste this and press **Run**:

```sql
create table public.syllaplan_profiles (
  id         text primary key,
  name       text not null,
  pw_hash    text not null,
  tokens     jsonb not null default '{}'::jsonb,
  state      jsonb,
  created    timestamptz,
  updated_at timestamptz default now()
);
-- Row level security on, and no policies: nobody can read or write the table from a browser.
-- Only the app, on the server, with the secret key below.
alter table public.syllaplan_profiles enable row level security;
```

3. Open **Project Settings → API Keys** and copy:
   - the **Project URL** (`https://xxxx.supabase.co`), and
   - a **Secret key** (`sb_secret_...`; on older projects it's the `service_role` key).
   This key can read everything in the project: put it only in Streamlit's Secrets, never in the repo or a chat.

Free Supabase projects pause after about a week with no use. If the app says it can't reach the
database, open the Supabase dashboard and press **Restore project**.

## 2. Deploy the app (Streamlit Community Cloud)

1. Go to https://share.streamlit.io and sign in with the GitHub account that owns the repo.
2. Press **Create app**, choose to deploy from a GitHub repo, and pick repo `AnatolyBarabanov/syllaplan`,
   branch `main`, main file `app.py`. Pick a short app address if it asks (e.g. `syllaplan-anatoly`).
   Because the repo is private, the app is private.
3. Open **Advanced settings → Secrets** and paste (with your values):

```toml
[supabase]
url = "https://xxxx.supabase.co"
key = "sb_secret_..."
```

4. Press **Deploy**. The first start takes a few minutes.
5. **Share → Invite viewers**: add Alex's and Ergi's emails (and your own other emails if needed).
   Free accounts can have one private app at a time.

## 3. Use it on every device

- Open the app link on the laptop, PC or phone. Streamlit asks you to sign in once (it checks you're invited),
  then Syllentra shows **Sign in / Create a profile**.
- Create your profile. To bring over what you already have on your laptop: on the laptop, Settings → Profile & data →
  **Download a backup**; online, Settings → Profile & data → **Restore a backup**.
- Tick **Keep me signed in on this device** on your own phone and computers (not on shared ones). It lasts 30 days.
  Changing your password or **Sign out on all devices** ends it everywhere.
- On a phone, add the page to your home screen (Share → Add to Home Screen) so it opens like an app.

## Running on your own computer (no setup)

Without the `[supabase]` secrets, `streamlit run app.py` keeps profiles in the `profiles/` folder next to the app
(ignored by git). The first profile you create can bring in your old `state.json`.

## What is stored where

| What | Where |
|---|---|
| Your courses, changes, schedule, settings | Supabase row for your profile (or `profiles/<name>.json` locally) |
| Your password | Only a salted PBKDF2-SHA256 hash |
| "Keep me signed in" | A random token in a browser cookie; only its SHA-256 hash in the database |
| Supabase secret key | Streamlit Secrets (server only) |
