"""Borrowing rules, kept in one place so they are easy to change."""
LOAN_PERIOD_DAYS = 14      # days a book can be kept before it is overdue
LATE_FEE_PER_DAY = 5.0     # currency units charged per overdue day
MAX_ACTIVE_LOANS = 3       # max books a member may hold at once
