# -*- coding: utf-8 -*-

import ast
from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)


class AIDataAccess(models.AbstractModel):
    _name = "ai.data.access"
    _description = "AI Data Access Layer"

    @api.model
    def execute_query(self, query):
        """
        Execute a safe data query.
        Query format: "model:field1,field2,field3:domain"
        Example: "sale.order:name,amount_total,state:[('state','=','sale')]"
        """
        try:
            parts = query.split(":")
            if len(parts) < 2:
                raise ValueError("Invalid query format")

            model_name = parts[0]
            fields_str = parts[1]
            domain = []

            if len(parts) > 2:
                domain = ast.literal_eval(parts[2])

            # Check if model exists
            if model_name not in self.env:
                raise ValueError(f"Model {model_name} not found")

            model = self.env[model_name]

            # Check fields exist
            fields_list = [f.strip() for f in fields_str.split(",")]
            valid_fields = []
            for field in fields_list:
                if field in model._fields:
                    valid_fields.append(field)

            if not valid_fields:
                raise ValueError(f"No valid fields found for model {model_name}")

            # Execute query with security
            records = model.search(domain, limit=100)
            data = records.read(valid_fields)

            return {
                "success": True,
                "count": len(data),
                "data": data,
                "fields": valid_fields,
            }

        except Exception as e:
            _logger.error(f"Query execution failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }

    @api.model
    def get_model_info(self, model_name):
        """Get information about a model's fields."""
        try:
            if model_name not in self.env:
                return {"success": False, "error": f"Model {model_name} not found"}

            model = self.env[model_name]
            fields_info = {}

            for field_name, field in model._fields.items():
                if field_name in [
                    "id",
                    "create_uid",
                    "create_date",
                    "write_uid",
                    "write_date",
                ]:
                    continue

                fields_info[field_name] = {
                    "type": field.type,
                    "string": field.string,
                    "required": field.required,
                    "readonly": field.readonly,
                }

            return {
                "success": True,
                "model": model_name,
                "name": model._description,
                "fields": fields_info,
            }

        except Exception as e:
            _logger.error(f"Failed to get model info: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }

    @api.model
    def get_available_models(self):
        """Get list of available models that can be accessed."""
        # Return common models used by AI skills
        common_models = {
            "sale.order": "Sales Orders",
            "sale.order.line": "Sales Order Lines",
            "crm.lead": "CRM Leads",
            "crm.opportunity": "Opportunities",
            "stock.quant": "Stock Quantities",
            "product.product": "Products",
            "purchase.order": "Purchase Orders",
            "account.move": "Accounting Entries",
            "account.invoice": "Invoices",
            "res.partner": "Partners/Customers",
            "mail.message": "Messages",
            "project.task": "Project Tasks",
            "helpdesk.ticket": "Helpdesk Tickets",
            "hr.employee": "Employees",
        }

        available = {}
        for model, description in common_models.items():
            if model in self.env:
                available[model] = description

        return {
            "success": True,
            "models": available,
        }

    @api.model
    def search_records(self, model_name, domain, fields=None, limit=10):
        """
        Search records with security check.
        Args:
            model_name: Name of the model
            domain: Search domain (list of tuples)
            fields: List of fields to return (default: all except internals)
            limit: Maximum number of records to return (default: 10)
        """
        try:
            if model_name not in self.env:
                return {"success": False, "error": f"Model {model_name} not found"}

            model = self.env[model_name]

            # Check read permissions
            if not model.check_access_rights("read", raise_exception=False):
                return {"success": False, "error": "No read access to this model"}

            # Execute search
            records = model.search(domain, limit=limit)

            if not records:
                return {
                    "success": True,
                    "count": 0,
                    "data": [],
                    "message": "No records found",
                }

            # Determine fields to read
            if not fields:
                # Exclude internal fields by default
                exclude_fields = [
                    "id",
                    "create_uid",
                    "create_date",
                    "write_uid",
                    "write_date",
                    "__last_update",
                ]
                fields = [f for f in model._fields.keys() if f not in exclude_fields]

            # Read data
            data = records.read(fields)

            return {
                "success": True,
                "count": len(data),
                "data": data,
                "fields": fields,
            }

        except Exception as e:
            _logger.error(f"Search failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }

    @api.model
    def get_record(self, model_name, record_id, fields=None):
        """Get a single record by ID."""
        try:
            if model_name not in self.env:
                return {"success": False, "error": f"Model {model_name} not found"}

            model = self.env[model_name]

            # Check read permissions
            if not model.check_access_rights("read", raise_exception=False):
                return {"success": False, "error": "No read access to this model"}

            record = model.browse(record_id)

            if not record.exists():
                return {"success": False, "error": "Record not found"}

            # Check record access
            if not record.check_access_rights("read", raise_exception=False):
                return {"success": False, "error": "No access to this record"}

            # Read data
            if not fields:
                exclude_fields = [
                    "id",
                    "create_uid",
                    "create_date",
                    "write_uid",
                    "write_date",
                    "__last_update",
                ]
                fields = [f for f in record._fields.keys() if f not in exclude_fields]

            data = record.read(fields)[0]

            return {
                "success": True,
                "data": data,
                "fields": fields,
            }

        except Exception as e:
            _logger.error(f"Failed to get record: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }

    @api.model
    def count_records(self, model_name, domain=None):
        """Count records matching a domain."""
        try:
            if model_name not in self.env:
                return {"success": False, "error": f"Model {model_name} not found"}

            model = self.env[model_name]

            if not model.check_access_rights("read", raise_exception=False):
                return {"success": False, "error": "No read access to this model"}

            count = model.search_count(domain or [])

            return {
                "success": True,
                "count": count,
            }

        except Exception as e:
            _logger.error(f"Count failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
