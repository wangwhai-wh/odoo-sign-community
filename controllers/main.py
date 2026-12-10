# -*- coding: utf-8 -*-
# Part of Odoo Community Extension. See LICENSE file for full copyright and licensing details.

import base64
import binascii
import mimetypes
import re
from urllib.parse import quote

from odoo import _, fields, http
from odoo.http import request


def _content_disposition(filename):
    """HTTP 头只能是 latin-1，中文文件名必须走 RFC 5987 的 filename*。"""
    filename = (filename or 'document').replace('"', '').replace('\r', '').replace('\n', '')
    ascii_name = re.sub(r'[^\x20-\x7E]', '_', filename) or 'document'
    return "inline; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_name, quote(filename))


def _binary(value):
    """Binary fields come back as BinaryValue objects in v20, or as raw base64 strings."""
    if isinstance(value, str):
        return base64.b64decode(value)
    return bytes(value)


class SignCommunityController(http.Controller):
    """Public signing pages: reachable with a token, no login required."""

    def _get_sign_request(self, token):
        return request.env['sign.request'].sudo().search([
            ('token', '=', token),
            ('active', '=', True),
        ], limit=1)

    def _render_page(self, sign_request, error=None):
        return request.render('sign_community.sign_page', {
            'sign_request': sign_request,
            'error': error,
            'csrf_token': request.csrf_token(),
        })

    @http.route(['/sign/<string:token>'], type='http', auth='public', methods=['GET'], csrf=False)
    def sign_page(self, token, **kwargs):
        sign_request = self._get_sign_request(token)
        if not sign_request:
            return request.not_found()
        return self._render_page(sign_request)

    @http.route(['/sign/<string:token>/submit'], type='http', auth='public', methods=['POST'], csrf=True)
    def sign_submit(self, token, **post):
        sign_request = self._get_sign_request(token)
        if not sign_request:
            return request.not_found()

        signature = post.get('signature') or ''
        signer_name = (post.get('signer_name') or '').strip()

        if sign_request.state not in ('draft', 'sent'):
            return self._render_page(sign_request, _('This signature request cannot be signed in its current state.'))
        if not signer_name:
            return self._render_page(sign_request, _('Please fill in the signer name.'))
        if ',' not in signature:
            return self._render_page(sign_request, _('Please sign in the signature area first.'))

        try:
            signature_b64 = signature.split(',', 1)[1]
            base64.b64decode(signature_b64)
        except (binascii.Error, ValueError):
            return self._render_page(sign_request, _('Invalid signature image data, please sign again.'))

        sign_request.write({
            'signer_name': signer_name,
            'state': 'signed',
            'signature': signature_b64,
            'signature_filename': '%s-signature.png' % (sign_request.name or 'sign').replace('/', '-'),
            'signed_on': fields.Datetime.now(),
            'signed_ip': request.httprequest.remote_addr or '',
        })
        if not sign_request._generate_signed_file():
            # Signing succeeded but the sealed copy could not be built (not a PDF,
            # or pypdf missing). Say so instead of silently returning an unsealed file.
            sign_request.message_post(body=_(
                'The document is signed, but no sealed copy was generated: the source file must be a '
                'PDF and pypdf has to be installed on the server.'))
        return self._render_page(sign_request)

    @http.route(['/sign/<string:token>/refuse'], type='http', auth='public', methods=['POST'], csrf=True)
    def sign_refuse(self, token, **post):
        sign_request = self._get_sign_request(token)
        if not sign_request:
            return request.not_found()
        if sign_request.state not in ('draft', 'sent'):
            return self._render_page(sign_request)
        sign_request.write({
            'state': 'refused',
            'refuse_reason': (post.get('reason') or '').strip() or _('No reason given'),
            'signed_ip': request.httprequest.remote_addr or '',
        })
        return self._render_page(sign_request)

    @http.route(['/sign/<string:token>/document'], type='http', auth='public', methods=['GET'], csrf=False)
    def sign_document(self, token, **kwargs):
        sign_request = self._get_sign_request(token)
        if not sign_request or not sign_request.datas:
            return request.not_found()
        if sign_request.state == 'cancel':
            # A cancelled request must not keep serving the contract to anyone holding the link.
            return request.not_found()
        content = _binary(sign_request.datas)
        filename = sign_request.filename or 'document.pdf'
        mimetype = mimetypes.guess_type(filename)[0] or 'application/pdf'
        return request.make_response(content, headers=[
            ('Content-Type', mimetype),
            ('Content-Length', str(len(content))),
            ('Content-Disposition', _content_disposition(filename)),
        ])

    @http.route(['/sign/<string:token>/signed'], type='http', auth='public', methods=['GET'], csrf=False)
    def sign_signed_document(self, token, **kwargs):
        """The original file with the sealing page appended (fallback: the original)."""
        sign_request = self._get_sign_request(token)
        if not sign_request:
            return request.not_found()
        if sign_request.state == 'cancel':
            return request.not_found()
        if sign_request.signed_datas:
            content = _binary(sign_request.signed_datas)
            filename = sign_request.signed_filename or 'signed.pdf'
        elif sign_request.datas:
            content = _binary(sign_request.datas)
            filename = sign_request.filename or 'document.pdf'
        else:
            return request.not_found()
        return request.make_response(content, headers=[
            ('Content-Type', mimetypes.guess_type(filename)[0] or 'application/pdf'),
            ('Content-Length', str(len(content))),
            ('Content-Disposition', _content_disposition(filename)),
        ])

    @http.route(['/sign/<string:token>/signature'], type='http', auth='public', methods=['GET'], csrf=False)
    def sign_signature(self, token, **kwargs):
        sign_request = self._get_sign_request(token)
        if not sign_request or not sign_request.signature:
            return request.not_found()
        content = _binary(sign_request.signature)
        return request.make_response(content, headers=[
            ('Content-Type', 'image/png'),
            ('Content-Length', str(len(content))),
            ('Content-Disposition', 'inline; filename="signature.png"'),
        ])

    @http.route(['/sign/<string:token>/seal'], type='http', auth='public', methods=['GET'], csrf=False)
    def sign_seal(self, token, **kwargs):
        sign_request = self._get_sign_request(token)
        if not sign_request or not sign_request.party_a_seal:
            return request.not_found()
        content = _binary(sign_request.party_a_seal)
        mimetype = 'image/png' if content.startswith(b'\x89PNG') else 'image/jpeg'
        return request.make_response(content, headers=[
            ('Content-Type', mimetype),
            ('Content-Length', str(len(content))),
            ('Content-Disposition', 'inline; filename="seal.%s"' % ('png' if mimetype == 'image/png' else 'jpg')),
        ])