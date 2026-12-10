# -*- coding: utf-8 -*-
# Part of Odoo Community Extension. See LICENSE file for full copyright and licensing details.
{
    'name': 'Sign (Community)',
    'version': '20.0.1.1.0',
    'category': 'Productivity/Sign',
    'summary': 'Online handwritten signature: templates, signing links and archived signature images',
    'description': """
Sign (Community)
================

Odoo Community does not ship the enterprise Sign app. This module provides a
lightweight replacement:

* Templates: upload the document to sign (PDF / image) as a template
* Signature requests: create a request from a template with a unique,
  publicly reachable signing link
* Online signing: the signer draws the signature in the browser canvas
* Audit trail: signature image, signing date, signer IP and state flow
* Two access levels: Sign User / Sign Manager, records isolated per company
""",
    'author': 'wangwhai-wh',
    'website': 'https://github.com/wangwhai-wh/odoo-sign-community',
    'license': 'LGPL-3',
    'depends': ['base', 'web', 'mail'],
    'data': [
        'security/sign_security.xml',
        'security/ir.access.csv',
        'data/sign_sequence.xml',
        'views/sign_template_views.xml',
        'views/sign_request_views.xml',
        'views/sign_portal_templates.xml',
        'views/sign_menus.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}