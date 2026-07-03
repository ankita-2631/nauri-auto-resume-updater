# Naukri Daily Profile Freshness Updater

Automates keeping a Naukri.com profile "fresh" so it ranks higher in recruiter
searches. Every day at a time you choose, it:

1. Logs into your Naukri account.
2. Re-uploads your resume (bumps the profile's *last updated* timestamp).
3. Briefly toggles your resume headline and restores it (a second freshness
   signal that needs no OTP), leaving the headline unchanged for recruiters.

> **Why not the mobile number?** Naukri gates every registered-mobile change
> behind OTP verification, so it can't be reliably automated without risking
> your contact details. The resume-headline toggle is the safe equivalent.

## Requirements

- Python 3.10+
- Google Chrome installed (the matching driver is downloaded automatically)

## Setup

```powershell
# 1. Create and activate a virtual environment (optional but recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your config from the template and edit it
Copy-Item .env.example .env
notepad .env
```

Fill in `.env`:

| Variable         | Meaning                                                        |
| ---------------- | -------------------------------------------------------------- |
| `NAUKRI_EMAIL`   | Your Naukri login email                                        |
| `NAUKRI_PASSWORD`| Your Naukri password                                           |
| `RUN_TIME`       | Daily run time, 24h `HH:MM` local time (e.g. `10:30`)          |
| `RESUME_PATH`    | Absolute path to the resume file to upload                     |
| `MOBILE_NUMBER`  | Optional / unused (kept for reference; OTP-gated by Naukri)    |
| `HEADLESS`       | `true` to run Chrome invisibly, `false` to watch it           |

## Usage

```powershell
# Start the scheduler (keeps running, fires daily at RUN_TIME)
python main.py

# Run a single update right now, then exit (good for testing)
python main.py --now

# Run once immediately AND keep the daily schedule
python main.py --now-loop
```

Logs are written to the console and to `naukri_updater.log`.

## Running it every day automatically

`python main.py` must stay running for the schedule to fire. Options:

- **Keep the terminal open**, or
- **Windows Task Scheduler**: create a task that runs
  `python C:\path\to\main.py --now` at your chosen time. In this mode you can
  set `RUN_TIME` to any value since Task Scheduler controls the timing.

## Security

Recommended, most secure setup for your password:

```powershell
# Store the password in the OS credential store (Windows Credential Manager).
# You type it at a hidden prompt; it is never written to disk in plaintext.
python main.py --set-password
```

Then delete the `NAUKRI_PASSWORD` line from your `.env`. Config automatically
reads the password from the credential store when it is not in `.env`.

Other safeguards already in place:

- `.env` is git-ignored and its file permissions are restricted to your user.
- The password and email are never written to logs. `naukri_updater.log`
  contains only status messages and non-sensitive selectors.
- Each run uses a fresh, temporary Chrome profile and calls `driver.quit()`, so
  no login session or cookies are persisted on disk.
- All traffic goes to `https://` Naukri endpoints.

## Notes & caveats

- **Credentials stay local.** They live only in your `.env` file, which is
  git-ignored. Never commit `.env`.
- **Selectors can break.** Naukri periodically changes their website markup. If
  a step stops working, update the selector constants near the top of
  [naukri.py](naukri.py).
- **Terms of Service.** Automating account activity may conflict with Naukri's
  Terms of Service. Use this on your own account and at your own discretion.
