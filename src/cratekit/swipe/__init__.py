"""The swipe app's engine (idea #1148): what each phone answered about each track.

A feature module, off unless enabled. ``answers`` is the pure half, the batch a
phone sends and the latest wins rule; ``store`` the library's record of them.
Empty of imports, so the registry's lazy import stays lazy (KTD7).
"""
