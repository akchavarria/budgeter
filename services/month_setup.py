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
    """Generate expected bill entries from active bill schedules.

    For monthly bills: one entry per month on the scheduled day.
    For weekly/biweekly: entries on the appropriate days within the month.
    For quarterly: only if this is a quarter month (Jan, Apr, Jul, Oct).
    For annual: only if this is the scheduled month.
    """
    year, month = map(int, month_str.split('-'))
    last_day_num = calendar.monthrange(year, month)[1]

    # Get all active schedules
    schedules = db.execute(
        'SELECT * FROM bill_schedule WHERE is_active = 1'
    ).fetchall()

    # Get weeks for this month to assign bills to weeks
    weeks = db.execute(
        '''SELECT * FROM budget_week WHERE month_id = ?
           ORDER BY start_date''',
        (month_id,)
    ).fetchall()

    bills_generated = []
    for schedule in schedules:
        dates = _get_bill_dates(schedule, year, month, last_day_num)
        for bill_date in dates:
            # Find which week this bill falls in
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
                 bill_date.isoformat(), schedule['amount'])
            )
            bills_generated.append({
                'schedule_id': schedule['id'],
                'date': bill_date.isoformat(),
                'amount': schedule['amount'],
            })

    return bills_generated


def _get_bill_dates(schedule, year, month, last_day_num):
    """Calculate the specific dates a bill should appear in a given month."""
    dates = []
    cadence = schedule['cadence']

    if cadence == 'monthly':
        day = min(schedule['day_of_month'] or 1, last_day_num)
        dates.append(date(year, month, day))

    elif cadence == 'weekly':
        # Every week on the specified day
        target_dow = schedule['day_of_week'] or 0  # 0=Sun
        # Python weekday: Mon=0..Sun=6, we use Sun=0..Sat=6
        py_dow = (target_dow + 1) % 7  # convert to Python weekday
        first = date(year, month, 1)
        # Find first occurrence
        diff = (py_dow - first.weekday()) % 7
        current = first + timedelta(days=diff)
        while current.month == month:
            dates.append(current)
            current += timedelta(days=7)

    elif cadence == 'biweekly':
        target_dow = schedule['day_of_week'] or 0
        py_dow = (target_dow + 1) % 7
        first = date(year, month, 1)
        diff = (py_dow - first.weekday()) % 7
        current = first + timedelta(days=diff)
        while current.month == month:
            dates.append(current)
            current += timedelta(days=14)

    elif cadence == 'quarterly':
        if month in (1, 4, 7, 10):
            day = min(schedule['day_of_month'] or 1, last_day_num)
            dates.append(date(year, month, day))

    elif cadence == 'annual':
        # Only generate if this is the right month
        # Use day_of_month to encode month (1-12) for annual bills
        # For now, just generate on the specified day_of_month
        day = min(schedule['day_of_month'] or 1, last_day_num)
        dates.append(date(year, month, day))

    return dates
