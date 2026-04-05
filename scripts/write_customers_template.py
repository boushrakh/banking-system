from pathlib import Path

content = '''{% extends "base.html" %}
{% block title %}Customers — Banking Management{% endblock %}
{% block page_title %}Customer Management{% endblock %}

{% block content %}
<div class="page-header d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
    <div>
        <h1 class="h4 mb-0 fw-semibold">Customer Management</h1>
        <p class="text-muted small mb-0">Browse, add, edit and remove customer records securely.</p>
    </div>
    <a href="{{ url_for('add_customer') }}" class="btn btn-primary" aria-label="Add New Customer">
        <i class="bi bi-plus-lg me-1"></i>Add New Customer
    </a>
</div>

<div class="card border-0 shadow-sm" style="border-radius:15px;">
    <div class="card-header bg-transparent border-0 pt-3 pb-0">
        <div class="row g-2 align-items-center">
            <div class="col-12 col-md-7">
                <form method="get" class="d-flex gap-2">
                    <div class="input-group input-group-sm w-100">
                        <span class="input-group-text bg-white"><i class="bi bi-search"></i></span>
                        <input name="search" class="form-control" type="search" placeholder="Search by name or email…" value="{{ search_query|default('') }}">
                    </div>
                    <button type="submit" class="btn btn-outline-primary btn-sm">Filter</button>
                </form>
            </div>
            <div class="col-12 col-md-5 text-md-end">
                <span class="badge bg-info text-dark">{{ customers|length }} result{{ '' if customers|length == 1 else 's' }}</span>
            </div>
        </div>
    </div>

    <div class="table-responsive">
        <table class="table table-hover align-middle mb-0 interactive-table" id="customersTable" data-details-title="Customer details">
            <thead style="background-color:#6f42c1;color:#fff;">
                <tr>
                    <th class="text-center fw-semibold small">Avatar</th>
                    <th class="fw-semibold small">ID</th>
                    <th class="fw-semibold small">Nom complet</th>
                    <th class="fw-semibold small">Email</th>
                    <th class="fw-semibold small">Telephone</th>
                    <th class="fw-semibold small">Nombre de Comptes</th>
                    <th class="fw-semibold small">Date d'adhesion</th>
                    <th class="fw-semibold small">Statut</th>
                    <th class="fw-semibold small text-end">Actions</th>
                </tr>
            </thead>
            <tbody>
                {% for customer in customers %}
                    {% set parts = (customer.name or '').split() %}
                    {% set first = parts[0] if parts|length > 0 else '' %}
                    {% set second = parts[1] if parts|length > 1 else '' %}
                    {% set initials = (first[:1] ~ second[:1])|upper %}
                    {% if initials == '' %}
                        {% set initials = ((customer.name or customer.email or 'C')[:1])|upper %}
                    {% endif %}
                    {% set accounts_count = customer.accounts_count|default(0) %}
                    <tr>
                        <td class="text-center">
                            <div class="rounded-circle d-flex align-items-center justify-content-center border border-2"
                                 style="width:38px;height:38px;background-color:#f8f9fa;">
                                <span class="fw-semibold small">{{ initials }}</span>
                            </div>
                        </td>
                        <td><span class="text-muted">#{{ customer.id }}</span></td>
                        <td>{{ customer.name|e }}</td>
                        <td>{{ customer.email or '—' }}</td>
                        <td>{{ customer.phone or '—' }}</td>
                        <td class="fw-semibold">{{ accounts_count }}</td>
                        <td><span class="text-muted small">{{ customer.created_at.strftime('%d/%m/%Y') if customer.created_at is not none else '—' }}</span></td>
                        <td>
                            {% if customer.status == 'Actif' %}
                                <span class="badge rounded-pill bg-success">Actif</span>
                            {% else %}
                                <span class="badge rounded-pill bg-secondary">Inactif</span>
                            {% endif %}
                        </td>
                        <td class="text-end">
                            <div class="btn-group btn-group-sm" role="group">
                                <a href="{{ url_for('customer_detail', customer_id=customer.id) }}" class="btn btn-outline-primary">View</a>
                                <a href="{{ url_for('edit_customer', customer_id=customer.id) }}" class="btn btn-outline-secondary">Edit</a>
                                <form method="post" action="{{ url_for('delete_customer', customer_id=customer.id) }}" class="d-inline" onsubmit="return confirm('Supprimer ce client ? Cette action est irréversible.');">
                                    <button type="submit" class="btn btn-outline-danger">Delete</button>
                                </form>
                            </div>
                        </td>
                    </tr>
                {% else %}
                    <tr>
                        <td colspan="9" class="text-center text-muted py-5">No customers found.</td>
                    </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>
{% endblock %}
'''
Path('templates/customers.html').write_text(content, encoding='utf-8')
