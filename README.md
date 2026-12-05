# Project ERASE Website

**A website where users can join events, read blog posts from the Project ERASE team, and learn more about how they can assist students in Guatemala.**

This website intends to serve as an online base of information regarding the operations, contributions, and needs of the Project ERASE team. It should include blog posts that board members can post covering relevant information or events about the project. The website should include an events calendar that provides guests a comprehensive list of activities run by Project ERASE, with the capability to RSVP to certain events. It should also include an interactive map, where board members can add locations that provide pop-up information about the impact the team has had on the locations they send supplies. It is also going to provide AI integration, in the form of a chatbot that can help users navigate to the information they wish to obtain.

## Installation

### Prerequisites

Python 3.12

### Add-ons

Django - Website framework to streamline building the application, with useful features that allow for secure handling of information.

### Installation Steps

1. Install Python for your Windows machine (currently download Python 3.12): https://www.python.org/downloads/.
2. Verify Python and pip installed with `python --version` and `pip --version`.
3. Navigate to the `code/ERASEwebsite` directory in the repository.
4. Enter the virtual environment by running `.venv\Scripts\Activate.ps1`.
5. Download the dependencies for the website from requirements.txt with `pip install -r requirements.txt`.
6. Verify packages by running `pip list`
7. Verify that all migrations are present in the repository by running `python manage.py makemigrations`. BE SURE THESE MIGRATION FILES ARE TRACKED.
8. Setup the migrations by running `python manage.py migrate`. 
9. To start the website in your local environment, run `python manage.py runserver`. To run test cases in the repository, run `python manage.py test`.

### Production vs. Local Environment

The students, workshops, reports, and event calendar Django apps share one
database. Locally, the project uses `db.sqlite3`; in production, it uses the
Neon PostgreSQL connection string in `DATABASE_URL`. Set that variable in the
Vercel project's Production environment (and Preview if needed). The Neon CLI
link command pulls the URL into the ignored local `.env` file; it does not set
the Vercel environment variable for you. Because Vercel redacts sensitive
values when pulling them for a local CLI build, also add the same connection
string as a GitHub Actions repository secret named `DATABASE_URL`. The deploy
workflow uses it during the prebuild and logs only its URL scheme.

The production GitHub Actions job runs Django migrations against Neon before
deploying the website. The app-specific migrations create the student,
workshop, report, and event/RSVP tables in this shared database. Existing data
in a local SQLite file is not copied automatically.

Uploaded images use the local `code/ERASEwebsite/media/` filesystem while
developing locally. When `CLOUDINARY_URL` is set, Django uses Cloudinary for
uploaded images instead; set this variable in the Vercel Production
environment. Vercel's application filesystem is not persistent across
deployments, so production uploads should use Cloudinary rather than local
media storage. Blog featured images are deleted from the active media storage
when their blog post is deleted.

In production, About profile images, the site logo, and blog featured images
upload directly from the browser to Cloudinary. Django issues a short-lived
signed upload request and verifies Cloudinary's response before saving the
asset reference, so image bytes do not pass through the Vercel function.
Configure `CLOUDINARY_URL` with the valid API key, API secret, and cloud name
from the Cloudinary console in Vercel Production. A Cloudinary
`AuthorizationRequired` response is an authentication/authorization failure;
verify those credentials and the key's upload permissions in Vercel without
sharing the secret.

Vercel runs a daily cron job to add completed calendar events to Workshop
Attendance. Configure the `CRON_SECRET` environment variable in Vercel; the
cron endpoint rejects requests unless they include its matching bearer token.
The daily schedule can take up to about 24 hours after an event ends to update
the report. Events created at or after their scheduled start time are not
added, and RSVP sign-ups are captured when the attendance row is created.

Changing the storage backend does not migrate files already referenced by
database records. Any existing production uploads that are not already in
Cloudinary need to be uploaded there and their stored file names updated
separately.

The production workflow also ensures one Django superuser exists. Add these as
GitHub Actions repository secrets: `DJANGO_SUPERUSER_USERNAME`,
`DJANGO_SUPERUSER_EMAIL`, and `DJANGO_SUPERUSER_PASSWORD`. They are needed by
the workflow only; they do not need to be set in Vercel. The password is set
when the account is first created and is not reset on later deployments.

## Functionality

Currently this website is a skeleton site, meant to showcase the branding and design possibilities. There are text buttons at the top of the site, that allow you to navigate to different pages.

The floating [site guide](code/ERASEwebsite/ARCHITECTURE.md#site-guide) answers page-finding questions and summarizes the current page without an AI API or per-message compute cost.

## Known Problems

No known issues.

## Contributing

1. Fork the repository.
2. Create your feature branch: `git checkout -b my-new-feature`
3. Commit your changes: `git commit -am 'Add some feature'`
4. Push to the branch: `git push origin my-new-feature`
5. Submit a pull request!

## Additional Documentation

* [Repository architecture](./ARCHITECTURE.md)
* [Django website architecture](./code/ERASEwebsite/ARCHITECTURE.md)
* [Sprint 1 Report](./Sprint1/Sprint_Report/Sprint1_Report.md)
* [Sprint 2 Report](./Sprint2/Sprint_Report/Sprint_Report2.md)
* [Sprint 3 Report](./Sprint3/Sprint_Report/Sprint_Report3.md)
* [Sprint 4 Report](./Sprint4/Sprint_Report/Sprint4_Report.md)

## License

https://github.com/McGavGav/Project-ERASE-Website/blob/main/LICENSE.txt

run the server by inputting: python manage.py runserver
