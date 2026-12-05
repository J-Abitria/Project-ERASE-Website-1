# Django website architecture

This directory contains the Django project, its apps, and the website's templates and frontend assets. For CI, deployment, and project records, see the [repository architecture guide](../../ARCHITECTURE.md).

## Django project and apps

| Directory | What it owns |
| --- | --- |
| [`mysite/`](mysite/) | Project settings, top-level URL routing, and the WSGI and ASGI entry points. |
| [`pages/`](pages/) | Home, About, sign-in, sign-up, accounts, and the custom staff panel. Also holds shared templates, frontend assets, and routes for several other apps. |
| [`blog/`](blog/) | Public blog posts and staff tools for drafting, editing, and publishing posts. |
| [`event_calendar/`](event_calendar/) | Events, RSVPs, staff attendee views, and [monthly calendar generation](event_calendar/calendar_maker.py). |
| [`workshops/`](workshops/) | Workshop and shipment records and the views and forms behind the impact map. |
| [`students/`](students/) | Student records, database filters, and the student database page. |
| [`reports/`](reports/) | Staff reporting dashboard, PDF export, and [analytics queries](reports/services.py). The [Instagram integration](reports/integrations/) and [social media sync command](reports/management/commands/) also live here. |
| [`locale/`](locale/) | Spanish translations under [`es/LC_MESSAGES/`](locale/es/LC_MESSAGES/). `django.po` is the translation source and `django.mo` is the compiled catalog. |

Inside each app, `views.py` handles requests, `models.py` defines database records, and `forms.py` handles input where present. `migrations/` tracks schema changes and `tests/` holds feature tests where present. The shared HTML lives in [`pages/templates/`](pages/templates/). Stylesheets, JavaScript, and images live in [`pages/static/pages/`](pages/static/pages/) under `css/`, `javascript/`, and `images/`.

## Where do I change this?

Start with [`mysite/urls.py`](mysite/urls.py) for top-level routing. It sends blog requests to [`blog/urls.py`](blog/urls.py) and includes [`pages/urls.py`](pages/urls.py) for the home page, calendar, shipment map, student database, and reports. Follow the matched route to its view, then look for the template it renders in `pages/templates/`.

For example, `/calendar/` is routed in `pages/urls.py` to `CalendarView` in `event_calendar/views.py`. That view prepares the calendar for `pages/templates/calendar.html`, which loads `calendar.js` from the shared static directory.

| Feature | Backend starting point | Page or frontend files | Tests |
| --- | --- | --- | --- |
| Home, About, and accounts | [`pages/views.py`](pages/views.py) | [`pages/templates/`](pages/templates/), including [`base.html`](pages/templates/base.html) for shared layout and navigation | [`pages/tests/`](pages/tests/) |
| Blog | [`blog/views.py`](blog/views.py) | [`post_list.html`](pages/templates/post_list.html), [`post_detail.html`](pages/templates/post_detail.html), [`post_form.html`](pages/templates/post_form.html) | |
| Events and RSVPs | [`event_calendar/views.py`](event_calendar/views.py) | [`calendar.html`](pages/templates/calendar.html), [`calendar.js`](pages/static/pages/javascript/calendar.js), [`rsvp_listing.html`](pages/templates/rsvp_listing.html), [`rsvp_detail.html`](pages/templates/rsvp_detail.html) | [`event_calendar/tests/`](event_calendar/tests/) |
| Impact map | [`workshops/views.py`](workshops/views.py) | [`shipment_map.html`](pages/templates/shipment_map.html), [`shipment_map.js`](pages/static/pages/javascript/shipment_map.js) | [`workshops/tests/`](workshops/tests/) |
| Student database | [`students/views.py`](students/views.py) | [`studentdb.html`](pages/templates/studentdb.html), [`studentdb.js`](pages/static/pages/javascript/studentdb.js) | [`students/tests/`](students/tests/) |
| Reports and PDF export | [`reports/views.py`](reports/views.py) | [`reports.html`](pages/templates/reports.html), [`reports.js`](pages/static/pages/javascript/reports.js) | [`reports/tests/`](reports/tests/) |

## Site guide

The floating site guide is included in the shared layout. The searchable page catalog and its English and Spanish copy are in [`site_guide.html`](pages/templates/site_guide.html). The browser-side search and page summaries are implemented in [`site_guide.js`](pages/static/pages/javascript/site_guide.js). Tests cover template visibility in [Python](pages/tests/test_site_guide.py) and search behavior in [JavaScript](pages/tests/site_guide.test.cjs).
