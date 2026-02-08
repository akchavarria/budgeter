"""Service for setting up a new budget month.

Generates weekly periods and expected bills from bill schedules.
"""

import calendar
from datetime import date, timedelta


def generate_weeks(db, month_id, month_str):
    """Generate weekly periods for a month.

    Weeks follow Sun-Sat calendar weeks:
    - Week 1 starts on the 1st (even if mid-week) and ends on following Saturday
    - Subsequent weeks are full Sun-Sat
    - Last week ends on the last day of the month (even if before Saturday)

    Weekly budgets are proportional to number of days.
    """
    year, month = map(int, month_str.split('-'))
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    total_days = (last_day - first_day).days + 1

    # Get the total discretionary budget for the month
    month_row = db.execute(
        'SELECT total_budget FROM budget_month WHERE id = ?', (month_id,)
    ).fetchone()
    total_budget = month_row['total_budget'] if month_row else 0

    weeks = []
    current = first_day
    week_number = 1

    while current <= last_day:
        start = current
        if week_number == 1:
            # First week: starts on the 1st, ends on next Saturday
            days_until_saturday = (5 - start.weekday()) % 7  # weekday(): Mon=0, Sun=6
            # We want Saturday: weekday()=5
            if start.weekday() == 6:
                # Sunday: ends next Saturday (6 days later)
                end = start + timedelta(days=6)
            else:
                end = start + timedelta(days=(5 - start.weekday()) % 7)
        else:
            # Subsequent weeks: Sun-Sat
            end = start + timedelta(days=6)

        # Cap at end of month
        if end > last_day:
            end = last_day

        num_days = (end - start).days + 1
        budget_amount = int(total_budget * num_days / total_days) if total_days > 0 else 0

        weeks.append({
            'month_id': month_id,
            'week_number': week_number,
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
            'num_days': num_days,
            'budget_amount': budget_amount,
        })

        current = end + timedelta(days=1)
        week_number += 1

    for w in weeks:
        db.execute(
            '''INSERT INTO budget_week
               (month_id, week_number, start_date, end_date, num_days, budget_amount)
               VALUES (?, ?, ?, ?, ?, ?)''',
            (w['month_id'], w['week_number'], w['start_date'],
             w['end_date'], w['num_days'], w['budget_amount'])
        )

    return weeks


def generate_expected_bills(db, month_id, month_str):
    """Generate expected bill entries from active bill schedules."""
    year, month = map(int, month_str.split('-'))
    last_day_num = calendar.monthrange(year, month)[1]

    schedules = db.execute(
        'SELECT * FROM bill_schedule WHERE is_active = 1'
    ).fetchall()

    weeks = db.execute(
        '''SELECT * FROM budget_week WHERE month_id = ?
           ORDER BY start_date''',
        (month_id,)
    ).fetchall()

    bills_generated = []
    for schedule in schedules:
        if schedule['anchor_date']:
            dates = _get_bill_dates(schedule, year, month, last_day_num)
        else:
            dates = _get_bill_dates_legacy(schedule, year, month, last_day_num)

        expected_amount = _calculate_expected_amount(db, schedule)

        for bill_date in dates:
            week_id = None
            for week in weeks:
                if week['start_date'] <= bill_date.isoformat() <= week['end_date']:
                    week_id = week['id']
                    break

            db.execute(
                '''INSERT INTO expected_bill
                   (schedule_id, month_id, week_id, expected_date, expected_amount)
                   VALUES (?, ?, ?, ?, ?)''',
                (schedule['id'], month_id, week_id,
                 bill_date.isoformat(), expected_amount)
            )
            bills_generated.append({
                'schedule_id': schedule['id'],
                'date': bill_date.isoformat(),
                'amount': expected_amount,
            })

    return bills_generated


def regenerate_expected_bills(db, month_id, month_str):
    """Regenerate expected bills, preserving matched/skipped ones.

    - Deletes pending/overdue bills
    - Re-generates from current active schedules
    - Skips schedule+date combos that already have matched/skipped bills
    """
    # Get existing matched/skipped bills to preserve
    preserved = db.execute(
        '''SELECT schedule_id, expected_date FROM expected_bill
           WHERE month_id = ? AND status IN ('matched', 'skipped')''',
        (month_id,)
    ).fetchall()
    preserved_set = {(r['schedule_id'], r['expected_date']) for r in preserved}

    # Delete pending/overdue bills
    db.execute(
        '''DELETE FROM expected_bill
           WHERE month_id = ? AND status IN ('pending', 'overdue')''',
        (month_id,)
    )

    year, month = map(int, month_str.split('-'))
    last_day_num = calendar.monthrange(year, month)[1]

    schedules = db.execute(
        'SELECT * FROM bill_schedule WHERE is_active = 1'
    ).fetchall()

    weeks = db.execute(
        '''SELECT * FROM budget_week WHERE month_id = ?
           ORDER BY start_date''',
        (month_id,)
    ).fetchall()

    bills_generated = []
    for schedule in schedules:
        if schedule['anchor_date']:
            dates = _get_bill_dates(schedule, year, month, last_day_num)
        else:
            dates = _get_bill_dates_legacy(schedule, year, month, last_day_num)

        expected_amount = _calculate_expected_amount(db, schedule)

        for bill_date in dates:
            # Skip if this combo already has a matched/skipped bill
            if (schedule['id'], bill_date.isoformat()) in preserved_set:
                continue

            week_id = None
            for week in weeks:
                if week['start_date'] <= bill_date.isoformat() <= week['end_date']:
                    week_id = week['id']
                    break

            db.execute(
                '''INSERT INTO expected_bill
                   (schedule_id, month_id, week_id, expected_date, expected_amount)
                   VALUES (?, ?, ?, ?, ?)''',
                (schedule['id'], month_id, week_id,
                 bill_date.isoformat(), expected_amount)
            )
            bills_generated.append({
                'schedule_id': schedule['id'],
                'date': bill_date.isoformat(),
                'amount': expected_amount,
            })

    return bills_generated


def _get_bill_dates(schedule, year, month, last_day_num):
    """Calculate bill dates using anchor_date and every_n."""
    dates = []
    cadence = schedule['cadence']
    every_n = schedule['every_n'] or 1
    anchor = date.fromisoformat(schedule['anchor_date'])

    if cadence == 'monthly':
        # Check if (current_month - anchor_month) % every_n == 0
        months_diff = (year - anchor.year) * 12 + (month - anchor.month)
        if months_diff % every_n == 0:
            day = min(anchor.day, last_day_num)
            dates.append(date(year, month, day))

    elif cadence == 'weekly':
        # Use anchor_date weekday, generate every every_n * 7 days
        first_of_month = date(year, month, 1)
        last_of_month = date(year, month, last_day_num)

        # Find how many intervals from anchor to start of month
        days_from_anchor = (first_of_month - anchor).days
        interval = every_n * 7

        if days_from_anchor >= 0:
            # Move forward from anchor in intervals to find first date >= first_of_month
            remainder = days_from_anchor % interval
            if remainder == 0:
                current = first_of_month
            else:
                current = first_of_month + timedelta(days=interval - remainder)
        else:
            # Anchor is in the future; step back
            remainder = (-days_from_anchor) % interval
            if remainder == 0:
                current = first_of_month
            else:
                current = first_of_month + timedelta(days=remainder)

        while current <= last_of_month:
            if current.month == month:
                dates.append(current)
            current += timedelta(days=interval)

    elif cadence == 'annual':
        # Only generate when month matches anchor month
        if month == anchor.month:
            # Check year interval
            years_diff = year - anchor.year
            if years_diff >= 0 and years_diff % every_n == 0:
                day = min(anchor.day, last_day_num)
                dates.append(date(year, month, day))

    return dates


def _get_bill_dates_legacy(schedule, year, month, last_day_num):
    """Legacy date calculation for bills without anchor_date."""
    dates = []
    cadence = schedule['cadence']

    if cadence == 'monthly':
        day = min(schedule['day_of_month'] or 1, last_day_num)
        dates.append(date(year, month, day))

    elif cadence == 'weekly':
        target_dow = schedule['day_of_week'] or 0  # 0=Sun
        py_dow = (target_dow + 1) % 7
        first = date(year, month, 1)
        diff = (py_dow - first.weekday()) % 7
        current = first + timedelta(days=diff)
        while current.month == month:
            dates.append(current)
            current += timedelta(days=7)

    elif cadence == 'annual':
        day = min(schedule['day_of_month'] or 1, last_day_num)
        dates.append(date(year, month, day))

    return dates


def _calculate_expected_amount(db, schedule):
    """Calculate expected bill amount, applying pct_increase if set."""
    if not schedule['pct_increase']:
        return schedule['amount']

    # Find most recent matched transaction for this schedule
    row = db.execute(
        '''SELECT t.amount FROM "transaction" t
           JOIN expected_bill eb ON t.expected_bill_id = eb.id
           WHERE eb.schedule_id = ? AND eb.status = 'matched'
           ORDER BY t.date DESC LIMIT 1''',
        (schedule['id'],)
    ).fetchone()

    if row:
        return int(abs(row['amount']) * (1 + schedule['pct_increase'] / 100))

    return schedule['amount']
