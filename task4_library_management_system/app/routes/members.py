from flask import Blueprint, jsonify

from .. import APIError
from ..models import Loan, Member, db
from ..utils import commit_or_conflict, get_json, get_or_404, query_list
from ..validators import validate_member

bp = Blueprint("members", __name__, url_prefix="/members")
DUP = "A member with this email already exists"


@bp.post("")
def create():
    m = Member(**validate_member(get_json()))
    db.session.add(m)
    commit_or_conflict(DUP)
    return jsonify(m.to_dict()), 201


@bp.get("")
def list_():
    return jsonify(query_list(
        Member, ["name", "email", "phone"], ["active"],
        {"id", "name", "email", "joined_at", "active"}, Member.to_dict,
        bool_fields=("active",)))


@bp.get("/<int:mid>")
def get(mid):
    return jsonify(get_or_404(Member, mid, "Member").to_dict())


@bp.put("/<int:mid>")
@bp.patch("/<int:mid>")
def update(mid):
    m = get_or_404(Member, mid, "Member")
    for k, v in validate_member(get_json(), partial=True).items():
        setattr(m, k, v)
    commit_or_conflict(DUP)
    return jsonify(m.to_dict())


@bp.delete("/<int:mid>")
def delete(mid):
    m = get_or_404(Member, mid, "Member")
    if any(l.is_active for l in m.loans):
        raise APIError("Cannot delete a member who has unreturned books", 409)
    db.session.delete(m)
    db.session.commit()
    return "", 204


@bp.get("/<int:mid>/history")
def history(mid):
    get_or_404(Member, mid, "Member")
    loans = Loan.query.filter_by(member_id=mid).order_by(Loan.issued_at.desc()).all()
    return jsonify({
        "loans": [l.to_dict() for l in loans],
        "total_late_fees": round(sum(l.late_fee for l in loans), 2),
    })
