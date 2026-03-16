from odoo import fields, models


class ModSaaSCaseTag(models.Model):
    _name = "modsaas.case.tag"
    _description = "Moderation Case Tag"
    _order = "name"

    name = fields.Char(required=True)
    color = fields.Integer()
    active = fields.Boolean(default=True)
