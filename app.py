from flask import Flask, request, url_for, session, redirect, render_template
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
import os
import time

# ✅ 변경점: 경로 설정 다 지우고 이거 한 줄이면 됩니다.
load_dotenv() 

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "random_key_for_session")
app.config['SESSION_COOKIE_NAME'] = 'Spotify Cookie'

# 설정 정보 가져오기
CLIENT_ID = os.getenv("SPOTIPY_CLIENT_ID")
CLIENT_SECRET = os.getenv("SPOTIPY_CLIENT_SECRET")
REDIRECT_URI = os.getenv("SPOTIPY_REDIRECT_URI") # http://127.0.0.1:5000/callback
TOKEN_INFO = "token_info"

def create_spotify_oauth():
    return SpotifyOAuth(
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        redirect_uri=REDIRECT_URI,
        scope="playlist-modify-public"
    )

# --- 라우트 설정 ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/create', methods=['POST'])
def create_playlist():
    # 로그인 토큰 확인
    token_info = session.get(TOKEN_INFO, None)
    if not token_info:
        return redirect(url_for('login'))

    # 토큰 만료시 갱신
    now = int(time.time())
    if token_info['expires_at'] - now < 60:
        sp_oauth = create_spotify_oauth()
        token_info = sp_oauth.refresh_access_token(token_info['refresh_token'])
    
    # 스포티파이 연결
    sp = spotipy.Spotify(auth=token_info['access_token'])
    user_id = sp.me()['id']

    # 1. 사용자 입력 받기 (웹 화면에서 입력한 가수 이름)
    artist_input = request.form['artist']
    
    # 2. 검색 로직 (님이 작성한 코드 반영)
    # 'artist:' 태그를 붙여서 정확도 높이기
    query = f"artist:{artist_input}" 
    results = sp.search(q=query, limit=50, type='track')
    tracks = results['tracks']['items']

    if not tracks:
        return render_template('index.html', message=f"❌ '{artist_input}' 검색 결과가 없습니다.")

    # 3. 중복 제거 및 필터링 (작성하신 로직 그대로!)
    selected_tracks = []
    seen_track_names = set()

    for track in tracks:
        track_name = track['name']
        
        # 이미 담은 곡이면 패스
        if track_name in seen_track_names:
            continue
        
        # 조건이 맞으면 추가 (여기서는 검색된 곡 다 넣도록 설정됨)
        # 피처링 포함 여부는 'or True' 때문에 현재는 모든 곡이 들어갑니다.
        if track['artists'][0]['name'].lower() == artist_input.lower() or True:
            selected_tracks.append(track['id'])
            seen_track_names.add(track_name)

    # 4. 플레이리스트 생성 및 결과 반환
    if selected_tracks:
        playlist_name = f"{artist_input} Best Collection 🎧"
        description = f"웹에서 생성된 {artist_input} 모음집입니다."
        
        # 플레이리스트 만들기
        playlist = sp.user_playlist_create(user_id, playlist_name, public=True, description=description)
        sp.playlist_add_items(playlist['id'], selected_tracks)
        
        # ✅ 중요: 플레이어 ID를 HTML로 보내줌 (임베드 플레이어용)
        return render_template('index.html', 
                             message=f"🎉 성공! 총 {len(selected_tracks)}곡이 담긴 리스트가 완성되었습니다.",
                             playlist_id=playlist['id'])
    else:
        return render_template('index.html', message="❌ 조건에 맞는 곡을 찾지 못했습니다.")

# --- 로그인/인증 관련 라우트 ---

@app.route('/login')
def login():
    sp_oauth = create_spotify_oauth()
    return redirect(sp_oauth.get_authorize_url())

@app.route('/callback')
def callback():
    sp_oauth = create_spotify_oauth()
    session.clear()
    code = request.args.get('code')
    token_info = sp_oauth.get_access_token(code)
    session[TOKEN_INFO] = token_info
    return redirect(url_for('index')) # 로그인 후 홈으로 이동

if __name__ == '__main__':
    app.run(debug=True, port=5000)