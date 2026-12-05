import streamlit as st
import base64

from email.mime.text import MIMEText
from urllib.parse import urlencode

from google_auth_oauthlib.flow import Flow
from google.auth.transport.requests import Request

from google.oauth2 import id_token

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# ----------------------------------
# 1. Application Configuration
# ----------------------------------

st.set_page_config(
    page_title="Smart Gmail Sender",
    page_icon="📧",
    layout="centered"
)

SCOPES = [
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/gmail.send"
]

CLIENT_CONFIG = {
    "web": {
        "client_id": st.secrets["google_oauth"]["client_id"],
        "client_secret": st.secrets["google_oauth"]["client_secret"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": [
            st.secrets["google_oauth"]["redirect_uri"]
        ]
    }
}

REDIRECT_URI = st.secrets["google_oauth"]["redirect_uri"]


# ----------------------------------
# 2. Session Initialization
# ----------------------------------

if "credentials" not in st.session_state:
    st.session_state.credentials = None

if "user_email" not in st.session_state:
    st.session_state.user_email = None

if "oauth_state" not in st.session_state:
    st.session_state.oauth_state = None


# ----------------------------------
# 3. Create OAuth Flow
# ----------------------------------

def create_flow(state=None):

    flow = Flow.from_client_config(
        CLIENT_CONFIG,
        scopes=SCOPES,
        state=state
    )

    flow.redirect_uri = REDIRECT_URI

    return flow


# ----------------------------------
# 4. Generate Google Login URL
# ----------------------------------

def configure_gmail():

    flow = create_flow()

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent"
    )

    st.session_state.oauth_state = state

    return authorization_url


# ----------------------------------
# 5. Handle OAuth Callback
# ----------------------------------

def handle_callback():

    query_params = st.query_params

    code = query_params.get("code")
    state = query_params.get("state")

    if not code:
        return

    if not state or state != st.session_state.oauth_state:
        st.error("Invalid OAuth state. Please try connecting again.")
        st.query_params.clear()
        return

    try:

        flow = create_flow(state=state)

        authorization_response = (
            REDIRECT_URI
            + "?"
            + urlencode({
                "code": code,
                "state": state
            })
        )

        flow.fetch_token(
            authorization_response=authorization_response
        )

        credentials = flow.credentials

        # Verify the Google ID token
        user_info = id_token.verify_oauth2_token(
            credentials.id_token,
            Request(),
            st.secrets["google_oauth"]["client_id"]
        )

        st.session_state.credentials = credentials

        st.session_state.user_email = user_info["email"]

        st.session_state.oauth_state = None

        st.query_params.clear()

        st.rerun()

    except Exception as error:

        st.error(f"Authentication failed: {error}")


# ----------------------------------
# 6. Refresh Access Token
# ----------------------------------

def get_credentials():

    credentials = st.session_state.credentials

    if credentials and credentials.expired:

        if credentials.refresh_token:

            credentials.refresh(Request())

            st.session_state.credentials = credentials

        else:

            st.session_state.credentials = None
            st.session_state.user_email = None

            return None

    return credentials


# ----------------------------------
# 7. Send Gmail
# ----------------------------------

def send_email(recipient, subject, body):

    credentials = get_credentials()

    if not credentials:
        raise Exception("Please configure your Gmail account again.")

    service = build(
        "gmail",
        "v1",
        credentials=credentials
    )

    message = MIMEText(body)

    message["to"] = recipient
    message["subject"] = subject

    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    create_message = {
        "raw": encoded_message
    }

    response = service.users().messages().send(
        userId="me",
        body=create_message
    ).execute()

    return response


# ----------------------------------
# 8. Application UI
# ----------------------------------

st.title("📧 Smart Gmail Sender")

st.write(
    "Connect your Gmail account and send emails directly "
    "from your account."
)

st.divider()


# Handle Google OAuth callback

if st.query_params.get("code"):

    handle_callback()


# ----------------------------------
# 9. Gmail Configuration
# ----------------------------------

if not st.session_state.credentials:

    st.subheader("Connect Your Gmail Account")

    st.info(
        "Connect your Google account to enable email sending."
    )

    if st.button(
        "Configure Gmail with Google",
        use_container_width=True
    ):

        authorization_url = configure_gmail()

        st.link_button(
            "Continue with Google",
            authorization_url,
            use_container_width=True
        )


# ----------------------------------
# 10. Connected User Interface
# ----------------------------------

else:

    credentials = get_credentials()

    if credentials:

        st.success("Gmail Connected Successfully!")

        st.write(
            f"**Connected Account:** "
            f"{st.session_state.user_email}"
        )

        st.divider()

        st.subheader("Compose Email")

        recipient = st.text_input(
            "Recipient Email Address"
        )

        subject = st.text_input(
            "Email Subject"
        )

        body = st.text_area(
            "Email Message",
            height=200
        )

        st.warning(
            "Please verify the recipient and message "
            "before sending."
        )

        if st.button(
            "Send Email",
            use_container_width=True
        ):

            if not recipient or not subject or not body:

                st.error(
                    "Please fill in all the fields."
                )

            else:

                try:

                    with st.spinner("Sending email..."):

                        response = send_email(
                            recipient,
                            subject,
                            body
                        )

                    st.success(
                        "Email sent successfully!"
                    )

                    st.write(
                        "Message ID:",
                        response["id"]
                    )

                except HttpError as error:

                    st.error(
                        f"Gmail API Error: {error}"
                    )

                except Exception as error:

                    st.error(
                        f"Error: {error}"
                    )

        st.divider()

        if st.button("Disconnect Gmail"):

            st.session_state.credentials = None
            st.session_state.user_email = None
            st.session_state.oauth_state = None

            st.rerun()