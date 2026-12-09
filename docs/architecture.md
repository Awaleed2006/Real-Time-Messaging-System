# Architecture

The browser interface uses HTML, CSS and JavaScript. Flask provides account, conversation, group and history HTTP endpoints. Flask-SocketIO handles live bidirectional message events. SQLite stores accounts, conversation membership and message history.

## Message flow
1. A user registers or logs in.
2. The browser opens an authenticated Socket.IO connection.
3. The user selects a conversation; the server checks membership before joining its room.
4. The client sends a message using JSON Protocol 1 or compact Protocol 2.
5. The server normalizes and validates sender, membership and message body.
6. The message is saved before being broadcast to active room members.
7. Offline recipients can retrieve saved messages from conversation history after returning.

The message ID is a database primary key, preventing duplicate insertion.

