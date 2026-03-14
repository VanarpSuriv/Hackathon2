# API Setup

- Request `/health` to verify the module.
- `POST /enroll` to enroll identities via an image upload and Name string.
- `GET /identities` view list of registered.
- `DELETE /identities/{id}` removes identity.
- Connect to `wss://localhost/ws/webrtc` for real time tracking. 
