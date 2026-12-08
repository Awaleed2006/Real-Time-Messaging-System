"""Reusable validation helpers for authenticated client requests."""

def validate_sender(authenticated_username, claimed_sender):
    if not authenticated_username or str(authenticated_username).casefold() != str(claimed_sender).casefold():
        raise ValueError("Sender does not match the logged-in account.")
    return authenticated_username
