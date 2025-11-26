import os
import shutil
import json
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# 현재 폴더 경로
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FOLDERS = ['input', 'output', 'processed']

for folder in FOLDERS:
    os.makedirs(os.path.join(BASE_DIR, folder), exist_ok=True)


@app.route('/api/next', methods=['GET'])
def get_next_file():
    input_dir = os.path.join(BASE_DIR, 'input')
    files = sorted([f for f in os.listdir(input_dir) if f.endswith('.json')])
    
    if not files:
        return jsonify({'status': 'empty'})

    # 파일 읽기
    target_file = files[0]
    with open(os.path.join(input_dir, target_file), 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 진행률 계산
    remain = len(files)
    done = len(os.listdir(os.path.join(BASE_DIR, 'processed')))
    total = remain + done
    
    return jsonify({
        'status': 'success',
        'filename': target_file,
        'data': data,
        'progress': f"{done} / {total} (남은 개수: {remain})"
    })


@app.route('/api/save', methods=['POST'])
def save_file():
    req = request.json
    filename = req.get('filename')
    content = req.get('content')

    # 카테고리 확인
    category = content.get('category', '') if isinstance(content, dict) else ''
    
    # 1. Output 저장 (덮어쓰기 모드)
    # 파일명 규칙: 원본파일명_done.json (날짜 제외)
    name, ext = os.path.splitext(filename)
    new_name = f"{name}_done{ext}"
    
    # 카테고리가 "알 수 없음"이면 output 폴더 안의 "알 수 없음" 폴더에 저장
    if category == '알 수 없음':
        output_dir = os.path.join(BASE_DIR, 'output', '알 수 없음')
        os.makedirs(output_dir, exist_ok=True)
    else:
        output_dir = os.path.join(BASE_DIR, 'output')
    
    # 'w' 모드는 파일이 존재하면 내용을 싹 지우고 새로 씁니다 (덮어쓰기)
    with open(os.path.join(output_dir, new_name), 'w', encoding='utf-8') as f:
        json.dump(content, f, indent=2, ensure_ascii=False)

    # 2. 원본 이동 (Input -> Processed)
    src = os.path.join(BASE_DIR, 'input', filename)
    dst = os.path.join(BASE_DIR, 'processed', filename)
    
    if os.path.exists(src):
        shutil.move(src, dst)
        
    return jsonify({'status': 'success'})


@app.route('/api/undo', methods=['POST'])
def undo_last_file():
    processed_dir = os.path.join(BASE_DIR, 'processed')
    input_dir = os.path.join(BASE_DIR, 'input')
    output_dir = os.path.join(BASE_DIR, 'output')
    unknown_dir = os.path.join(BASE_DIR, 'output', '알 수 없음')
    
    # 1. output 폴더와 "알 수 없음" 폴더에서 모든 _done 파일 찾기
    all_output_files = []
    
    # output 폴더 확인 (직접 저장된 파일들)
    if os.path.exists(output_dir):
        try:
            output_files = [f for f in os.listdir(output_dir) if f.endswith('_done.json')]
            all_output_files.extend([os.path.join(output_dir, f) for f in output_files])
        except OSError:
            pass
    
    # "알 수 없음" 폴더 확인 (output/알 수 없음 안의 파일들)
    if os.path.exists(unknown_dir):
        try:
            unknown_files = [f for f in os.listdir(unknown_dir) if f.endswith('_done.json')]
            all_output_files.extend([os.path.join(unknown_dir, f) for f in unknown_files])
        except OSError:
            pass
    
    if not all_output_files:
        return jsonify({'status': 'empty', 'message': '되돌릴 작업이 없습니다.'})
    
    # 가장 최근에 수정된 output 파일 찾기
    latest_output_path = max(all_output_files, key=os.path.getmtime)
    latest_output_filename = os.path.basename(latest_output_path)
    
    # 2. Output 파일명에서 원본 파일명 추출 (_done 제거)
    # 예: input_done.json -> input.json
    if not latest_output_filename.endswith('_done.json'):
        return jsonify({'status': 'error', 'message': '잘못된 파일 형식입니다.'})
    
    original_filename = latest_output_filename.replace('_done.json', '.json')
    
    # 3. Processed 폴더에서 원본 파일 찾기
    processed_file_path = os.path.join(processed_dir, original_filename)
    
    if not os.path.exists(processed_file_path):
        return jsonify({'status': 'error', 'message': f'원본 파일을 찾을 수 없습니다: {original_filename}'})
    
    # 4. 원본 파일 복구 (Processed -> Input)
    try:
        shutil.move(processed_file_path, os.path.join(input_dir, original_filename))
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'파일 복구 실패: {str(e)}'})
    
    # 5. Output 파일 삭제하기
    try:
        os.remove(latest_output_path)
        print(f"Output 파일 삭제됨: {latest_output_filename}")
    except Exception as e:
        print(f"Output 파일 삭제 실패 (무시): {str(e)}")
    
    return jsonify({'status': 'success', 'filename': original_filename})


if __name__ == '__main__':
    print("=" * 50)
    print("작업 도구 실행 중...")
    print("브라우저를 켜고 index.html을 여세요.")
    print("=" * 50)
    app.run(port=5000, debug=True)

