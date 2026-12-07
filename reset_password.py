"""
Set a new password for a Syllentra profile saved on this computer (profiles/ folder).
Your courses, plan and history stay as they are; only the password changes.

Run it from the project folder (next to app.py):
    python reset_password.py
"""
import getpass

import accounts

backend = accounts.LocalBackend()
names = {pid: acc.get("name", pid) for pid, acc in backend._accounts().items()}
if not names:
    raise SystemExit("No profiles found. Put the old 'profiles' folder next to app.py first.")

print("Profiles on this computer:")
for pid, name in names.items():
    print(f"  {name}")
name = input("Which profile? Type the name: ").strip()
account = backend.get(accounts.profile_id(name))
if not account:
    raise SystemExit(f"No profile called '{name}'.")

while True:
    new = getpass.getpass("New password (at least 8 characters, letters and numbers): ")
    problem = accounts.password_problem(new)
    if problem:
        print(problem)
        continue
    if getpass.getpass("Type it again: ") != new:
        print("The two passwords don't match. Try again.")
        continue
    break

account["pw_hash"] = accounts.hash_password(new)
account["tokens"] = {}          # signs out any browser that was still signed in
backend.put(account)
print(f"Done. Sign in as '{account['name']}' with the new password.")
