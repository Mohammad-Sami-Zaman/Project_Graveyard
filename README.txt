DIGITAL GRAVEYARD - your project with the new features added
=============================================================

HOW TO RUN (3 commands, in the project folder)

    pip install django pillow
    python manage.py makemigrations
    python manage.py migrate
    python manage.py runserver

Then open http://127.0.0.1:8000/
(Your old data in db.sqlite3 is kept. "migrate" only adds the new tables.)

WHAT WAS ADDED  (everything else is your original code)

Models (models.py)
  Grave.price_per_year      price of one year in that grave
  BurialRecord.fee          total fee of the burial (+ small helper methods)
  Booking                   customer request for a grave
  Renewal                   history of every burial extension
  Payment                   money received for a burial
  (also: CustomUser default role fixed from 'Staff' to 'Customer')

Admin features
  Bookings            approve (creates person + burial + marks grave occupied) or reject
  Burial details      one page per burial: info, fees, renewals, payments
  Renew               extends the burial period and saves it in the renewal history
  Archive             closes a burial and frees the grave (record is kept)
  Burial History      list of all old (archived / expired) burials
  Grave History       button in the grave list: everyone ever buried in that grave
  Payments            add a payment to a burial, see all payments
  Dashboard alerts    pending bookings, ended periods, periods ending in 90 days

Customer features
  Book a Grave        choose an available grave; fee = price per year x years
  My Bookings         see status + admin message, cancel a pending request
  My Graves           approved graves with days left, fee, paid and balance

WHERE THE NEW CODE IS
  Graveyard_App/models.py   -> bottom: Booking, Renewal, Payment
  Graveyard_App/forms.py    -> bottom: BookingForm, RenewalForm, PaymentForm
  Graveyard_App/views.py    -> bottom: all new views (each one is short and commented)
  Graveyard_App/urls.py     -> bottom: new routes
  templates/bookings, templates/payments, plus burial_detail, burial_history, grave_history

SMALL FIXES IN YOUR OLD FILES
  dashboard.html and customer_graveyard.html had stray ```html lines
  login.html and register.html started with a stray <escape>


PUBLIC WEBSITE (added)
======================

Opening http://127.0.0.1:8000/ now shows a public home page instead of the
login page. No login is needed to look around.

  /                 Public home page: about, services, how it works, contact
  /graveyard-map/   Public graveyard map (Available, Booked, Occupied)
  /login/           Login page (moved here from /)
  /register/        Register page (unchanged)

Public map privacy
  Visitors see the grave ID, section, row, column and status.
  For an occupied grave they also see the burial date and burial period.
  They never see the deceased person's name or personal details, customer
  details, payments or grave notes.

Services need login
  When a visitor picks a service (booking, reservation, family graves,
  maintenance, search, my graves) they are asked to log in or register,
  and are then taken straight back to the service they picked.
  Links to other websites are ignored, so the redirect cannot be misused.

Logout now returns to the public home page.
Admin, Staff and Customer dashboards work exactly as before.

Change the contact details
  Graveyard_App/views.py -> PUBLIC_CONTACT (near the bottom of the file).
  The address, phone and email there are placeholders.

Files added
  Graveyard_App/templates/public/public_base.html, home.html, graveyard_map.html
  static/css/public/public_base.css, home.css, graveyard_map.css

Files changed
  Graveyard_App/views.py      login/register return to the chosen service,
                              logout goes home, public views at the bottom
  Graveyard_App/urls.py       "/" = home, "/login/" = login, "/graveyard-map/"
  Project_Graveyard/settings.py  LOGOUT_REDIRECT_URL = 'home'
  templates/Auth/login.html, register.html
                              hidden "next" field, "Back to Home" link
  Graveyard_App/tests.py      tests for the public pages and login flow
                              (run: python manage.py test Graveyard_App)

FIX: gold buttons on the customer dashboard
  static/css/Project/customer_dashboard.css
  The hover glow of each action card was drawn on top of the gold buttons
  ("View Graveyard Map", "Book a Grave", "Submit Family Request",
  "Request Maintenance") and caught the clicks. The glow now lets clicks
  pass through and sits behind the card content.

ADDED: Muslim graveyard photo on the home page hero
  static/images/muslim-graveyard-hero.jpg   real photo (Unsplash License, free)
  static/images/muslim-graveyard-hero_CREDIT.txt   photographer, link, license
  static/css/public/home.css                shows it in the hero section only,
                                            darkened and faded into the sky
  The hero text, buttons and "Graveyard at a Glance" numbers are unchanged.
  The background animation (sky, moon, stars, fog, fireflies) is unchanged.
  To use another photo, replace muslim-graveyard-hero.jpg with a file of the
  same name.

CHANGED: theme made a little lighter for easier reading
  static/css/global/variables.css  background, card, border and grey-text
                                   colours lifted a little (same colours,
                                   same gold/green/red accents)
  static/css/global/base.css       page background gradient a little lighter
  static/css/global/ambient.css    softer dark edges (vignette)
  Dark card colours written directly in the page stylesheets were lifted by
  the same small amount. No layout, page structure or animation changed.
  To go darker or lighter again, edit the "Night & stone surfaces" values
  at the top of static/css/global/variables.css.

ADDED: documents in the customer booking form
  Customers must now attach a document about the deceased person when they
  book a grave (NID, birth certificate, death certificate, hospital/doctor
  certificate or other), plus one optional extra document.
    - Allowed: PDF, JPG, JPEG, PNG. Largest size: 5 MB each.
    - Files are saved in media/booking_documents/ with random names.
    - Only an Admin, or the customer who sent the booking, can open them
      (link: /bookings/<id>/document/main/ or .../extra/).
    - Admin > Bookings > a booking now shows an "Uploaded Documents" card
      with "View Document" buttons.
    - Deleting a booking also deletes its files.
  Files changed: models.py (Booking: document_type, document, extra_document),
    forms.py (BookingForm), views.py (booking_create, booking_delete,
    new booking_document view), urls.py, templates/bookings/booking_form.html,
    templates/bookings/admin_booking_detail.html, tests.py
  New migration: Graveyard_App/migrations/0015_booking_documents.py
    (already applied to the included db.sqlite3; on another database run
     "python manage.py migrate").
  Old bookings made before this change simply show "No document was uploaded".

ADDED: Light mode / Dark mode (light is the default)
  - Every page now opens in a light theme. A "Dark mode" / "Light mode"
    button at the bottom right of every page switches between the two, and
    the browser remembers the choice.
  - Dark mode is the original night theme, unchanged.
  New files:
    static/css/global/light-theme.css   all light-theme colours
    static/js/global/theme.js           the switch button
  Changed files (one small script in <head>, one CSS link, one JS link each):
    templates/master/base.html, master/base-form.html,
    Auth/auth_base.html, public/public_base.html
  To make dark the default instead, change 'light' to 'dark' in the small
  "Light / Dark mode" script at the top of those four layout files.
