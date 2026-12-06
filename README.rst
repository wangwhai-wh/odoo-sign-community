.. image:: https://odoo-community.org/logo.png

==============
Sign (Community)
==============

Lightweight replacement for the enterprise *Sign* app, for Odoo 20.0 Community.

Features
========

* Signature templates: upload the document to sign (PDF or image)
* Signature requests with a unique reference (``SGN/YYYY/0001``) and a public
  signing link that does not require any login
* In-browser handwritten signature on an HTML5 canvas (mouse, pen or touch)
* Audit trail: signature image, signing date, signer IP, refusal reason
* Refusal flow and state machine (Draft, To Sign, Signed, Refused, Cancelled)
* Two access levels (User / Manager), multi-company isolation

Configuration
=============

#. Install the module.
#. Create a template under *Sign > Signature Templates* and attach the document.
#. Optional: grant *Sign / Manager* to the users who maintain templates.

Usage
=====

Create a signature request, choose the template, fill in the signer name and
send it. Share the *Signing Link* with the signer: opening it in any browser is
enough to read the document and draw the signature. The signed image and the
signing date are stored on the request.

Bug Tracker
===========

Bugs are tracked on the project issue tracker.

Credits
=======

License: LGPL-3. See the ``LICENSE`` file.