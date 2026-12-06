# -*- coding: utf-8 -*-
# Part of Odoo Community Extension. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class SignTemplate(models.Model):
    _name = 'sign.template'
    _description = 'Signature Template'
    _order = 'name'

    name = fields.Char(string='Template Name', required=True)
    datas = fields.Binary(string='Template File', attachment=True, required=True)
    filename = fields.Char(string='File Name')
    description = fields.Text(string='Description')
    party_a_name = fields.Char(string='Party A Name')
    party_a_seal = fields.Binary(
        string='Party A Seal', attachment=True,
        help='Company stamp image (PNG or JPG). It is stamped on the sealing page appended to every signed document.')
    seal_filename = fields.Char(string='Seal File Name')
    request_ids = fields.One2many('sign.request', 'template_id', string='Signature Request')
    request_count = fields.Integer(string='Requests Count', compute='_compute_request_count')
    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        default=lambda self: self.env.company)
    active = fields.Boolean(string='Active', default=True)

    @api.depends('request_ids')
    def _compute_request_count(self):
        for template in self:
            template.request_count = len(template.request_ids)