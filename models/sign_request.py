# -*- coding: utf-8 -*-
# Part of Odoo Community Extension. See LICENSE file for full copyright and licensing details.

import base64
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from . import sign_pdf


class SignRequest(models.Model):
    _name = 'sign.request'
    _inherit = ['mail.thread']
    _description = 'Signature Request'
    _order = 'create_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(
        string='Reference', default=lambda self: _('New'), readonly=True, copy=False, index=True)
    subject = fields.Char(string='Subject', required=True)
    template_id = fields.Many2one(
        'sign.template', string='Signature Template', ondelete='restrict', check_company=True)
    datas = fields.Binary(string='Document to Sign', attachment=True)
    filename = fields.Char(string='Document Filename')
    signer_name = fields.Char(string='Signer Name', required=True)
    signer_email = fields.Char(string='Signer Email')
    partner_id = fields.Many2one(
        'res.partner', string='Contact', check_company=True)
    message = fields.Text(string='Signing Instructions')
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('sent', 'To Sign'),
            ('signed', 'Signed'),
            ('refused', 'Refused'),
            ('cancel', 'Cancelled'),
        ],
        string='Status', default='draft', required=True, readonly=True,
        copy=False, index=True)
    token = fields.Char(
        string='Access Token', default=lambda self: uuid.uuid4().hex,
        readonly=True, copy=False, index=True)
    sign_url = fields.Char(string='Signing Link', compute='_compute_sign_url')
    signature = fields.Binary(string='Signature Image', attachment=True, readonly=True)
    signature_filename = fields.Char(string='Signature Filename', readonly=True)
    party_a_name = fields.Char(string='Party A Name')
    party_a_seal = fields.Binary(string='Party A Seal', attachment=True)
    signed_datas = fields.Binary(string='Signed Document', attachment=True, readonly=True)
    signed_filename = fields.Char(string='Signed Filename', readonly=True)
    signed_size = fields.Integer(string='Signed Size (bytes)', readonly=True)
    has_signed_file = fields.Boolean(string='Sealed Copy', compute='_compute_has_signed_file')
    sealed_missing = fields.Boolean(
        string='Sealed Copy Missing', compute='_compute_sealed_missing',
        help='True when the request is signed but the sealed copy could not be generated.')
    signed_on = fields.Datetime(string='Signed on', readonly=True)
    signed_ip = fields.Char(string='Signed IP', readonly=True)
    refuse_reason = fields.Text(string='Refusal Reason', readonly=True)
    user_id = fields.Many2one(
        'res.users', string='Created by', default=lambda self: self.env.user)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        default=lambda self: self.env.company)
    active = fields.Boolean(string='Active', default=True)

    _token_uniq = models.Constraint(
        'unique(token)',
        'The access token must be unique.',
    )

    @api.depends('signed_datas')
    def _compute_has_signed_file(self):
        for record in self:
            record.has_signed_file = bool(record.signed_datas)

    @api.depends('state', 'signed_datas')
    def _compute_sealed_missing(self):
        for record in self:
            record.sealed_missing = record.state == 'signed' and not record.signed_datas

    @api.depends('token')
    def _compute_sign_url(self):
        base_url = (self.get_base_url() or '').rstrip('/')
        for record in self:
            record.sign_url = '%s/sign/%s' % (base_url, record.token) if record.token else ''

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sign.request') or _('New')
            if not vals.get('token'):
                vals['token'] = uuid.uuid4().hex
            # The document is normally copied from the template by the onchange;
            # also do it here so imports and API calls get a signable file.
            if vals.get('template_id') and not vals.get('datas'):
                template = self.env['sign.template'].browse(vals['template_id'])
                if template.datas:
                    vals['datas'] = template.datas
                    vals.setdefault('filename', template.filename or template.name)
                if template.party_a_seal:
                    vals.setdefault('party_a_seal', template.party_a_seal)
                if template.party_a_name:
                    vals.setdefault('party_a_name', template.party_a_name)
        return super().create(vals_list)

    @api.onchange('template_id')
    def _onchange_template_id(self):
        for record in self:
            if record.template_id:
                record.datas = record.template_id.datas
                record.filename = record.template_id.filename
                record.party_a_seal = record.template_id.party_a_seal
                record.party_a_name = record.template_id.party_a_name
                if not record.subject:
                    record.subject = record.template_id.name

    def action_send(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_('Only draft signature requests can be sent.'))
            if not record.datas:
                raise UserError(_('Attach the document to sign, or pick a template, before sending.'))
            record.state = 'sent'
            record.message_post(body=_(
                'Signature request sent to %(signer)s &lt;%(email)s&gt;. Signing link: %(link)s',
                signer=record.signer_name, email=record.signer_email or '-', link=record.sign_url))
        return True

    def action_cancel(self):
        for record in self:
            if record.state == 'signed':
                raise UserError(_('A signed request cannot be cancelled.'))
            record.state = 'cancel'
            record.message_post(body=_('Signature request cancelled; its signing link no longer serves the document.'))
        return True

    def action_reset_draft(self):
        for record in self:
            if record.state == 'signed':
                raise UserError(_('A signed request cannot be reset to draft.'))
            record.state = 'draft'
            record.signature = False
            record.signed_on = False
            record.signed_ip = False
            record.refuse_reason = False
            record.signed_datas = False
            record.signed_filename = False
            record.signed_size = 0
        return True

    def action_generate_signed_file(self):
        """Regenerate the sealed copy (after a stamp or a name was changed)."""
        for record in self:
            if record.state != 'signed':
                raise UserError(_('Only signed requests get a sealed copy.'))
            if not record._generate_signed_file():
                raise UserError(_(
                    'The sealed copy could not be generated: the file must be a PDF and both '
                    'reportlab and pypdf have to be available on the server.'))
        return True

    def _signing_date_text(self):
        """签署当天，按用户时区格式化，用来填进合同里的“签订日期”。"""
        self.ensure_one()
        moment = self.signed_on or fields.Datetime.now()
        local = fields.Datetime.context_timestamp(self, moment)
        return '%d 年 %02d 月 %02d 日' % (local.year, local.month, local.day)

    def _generate_signed_file(self):
        """Append the sealing page to the original file. Returns True on success."""
        self.ensure_one()
        if not self.datas or not self.signature:
            return False
        original = sign_pdf._to_bytes(self.datas)
        content = sign_pdf.build_signed_pdf(self, original, self._signing_date_text())
        if not content:
            return False
        filename = self.filename or 'document.pdf'
        stem = filename.rsplit('.', 1)[0] if '.' in filename else filename
        self.write({
            'signed_datas': base64.b64encode(content).decode(),
            'signed_filename': '%s（已签署）.pdf' % stem,
            'signed_size': len(content),
        })
        return True

    def action_preview(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/sign/%s' % self.token,
            'target': 'new',
        }

    def action_download_signed(self):
        self.ensure_one()
        if not self.signed_datas:
            raise UserError(_('This request has no sealed copy yet.'))
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s/%s/signed_datas/%s?download=true' % (
                self._name, self.id, self.signed_filename or _('signed.pdf')),
            'target': 'self',
        }

    def action_download_file(self):
        self.ensure_one()
        if not self.datas:
            raise UserError(_('This request has no document to sign yet.'))
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s/%s/datas/%s?download=true' % (
                self._name, self.id, self.filename or self.name),
            'target': 'self',
        }