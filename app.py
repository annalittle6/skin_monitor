import os
import csv
import requests
import datetime
from flask import Flask, render_template, request, redirect, url_for, send_from_directory


app = Flask(__name__)
app.secret_key= "skin_health_key"
# tells applocation where to save files uploaded by users on your server
# display uploaded images back to user on the webpage
app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

#API Integration
def get_uv_and_advice(lat, lon):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=uv_index_max&timezone=auto"
    try:
        response = requests.get(url, timeout =5).json()
        uv_index = response['daily']['uv_index_max'][0] # get first day's value from list
        uv_index = float(uv_index) #in case returned as string/ decimal 
    except Exception as e:
        print(f"Error retrieving UV data: {e}")
        uv_index= 0.0
        
    if uv_index < 3:
        advice = "Low danger. UV blocking sunglasses advised."
    elif uv_index < 6:
        advice = "Moderate risk. Broad spectrum SPF 30+, wide-brimmed hat & UV blocking sunglasses advised."
    elif uv_index < 8:
        advice = "High risk. Avoid long periods of time in sun, reapply SPF 30+ every 2 hours, protective clothing & sunglasses advised."
    else:
        advice = "Very high/extreme risk. Avoid sun exposure from 10AM - 4PM."

    return uv_index, advice
    

#CSV Engine
CSV_FILE = 'database.csv'
CSV_HEADERS = ['date', 'spot_id', 'photo_filename', 'asymmetry', 'border', 'color', 'diameter', 'evolution', 'confidence_score', 'risk_level', 'uv_index']

def initialize_database():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode = 'w', newline= '', encoding= 'utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(CSV_HEADERS)

initialize_database()

#ABCDE risk evaluation
def calculate_skin_risk(answers):
    weights = {'asymmetry': 15, 'border': 15, 'color': 15, 'diameter': 25, 'evolution': 30}

    score = 0
    for key, value in answers.items():
        if value is True or value == "True":
            score+= weights[key]

    if score <= 30:
        level = "LOW RISK"
        color = "green"
    elif score <= 60:
        level = "MEDIUM RISK"
        color = "yellow"
    else: 
        level = "HIGH RISK"
        color = "red"

    return score, level, color

# Flask 
# homepage
@app.route('/')
def index():
    #seattle coordinates if lookup fails
    lat, lon = 47.6062, -122.3321
    try:
        geo_response = requests.get('http://ip-api.com/json', timeout=3).json()
        if geo_response.get('status') == 'success':
            lat = geo_response.get('lat')
            lon = geo_response.get('lon')
    except Exception: 
        pass
    
    uv, advice = get_uv_and_advice(lat, lon)
    return render_template('index.html', uv=uv, advice=advice)

@app.route('/log-spot', methods = ['POST'])
def log_spot():
    spot_id = request.form.get('spot_id').strip().lower()
    file = request.files.get('photo')
    csv_photo_path = ""

    if file and file.filename != '':
        from werkzeug.utils import secure_filename
        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        filename = secure_filename(f"{spot_id}_{timestamp}_{file.filename}")
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        saved_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        print("File size:", os.path.getsize(saved_path), "bytes")

    abcde_answers = {
        'asymmetry': 'asymmetry' in request.form,
        'border': 'border' in request.form,
        'color': 'color' in request.form,
        'diameter': 'diameter' in request.form,
        'evolution': 'evolution' in request.form
    }

    score, level, color = calculate_skin_risk(abcde_answers)

    lat, lon = 47.6062, -122.3321
    try:
        geo_response = requests.get('http://ip-api.com', timeout=3).json()
        if geo_response.get('status') == 'success':
            lat = geo_response.get('lat')
            lon = geo_response.get('lon')
    except Exception: 
        pass

    uv, _ = get_uv_and_advice(lat, lon)
    with open(CSV_FILE, mode = 'a', newline= '', encoding = 'utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
        # getting exact date and time with strftime
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), spot_id, filename, 
            abcde_answers['asymmetry'], abcde_answers['border'], abcde_answers['color'],
            abcde_answers['diameter'], abcde_answers['evolution'], score, level, uv
        ])

    return redirect(url_for('report', target_spot= spot_id))


#Patient report
#Read CSV spreadsheet file, filter out past logs for a specific spot and pass that data into
# report.html so user can see results
@app.route('/report')
def report():
    #finding what spot to look at
    target_spot = request.args.get('target_spot', '').strip().lower()
    all_entries = []

    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='r', encoding = 'utf-8') as f:
            reader = csv.DictReader(f)
            all_entries = [ row for row in reader if row['spot_id'].strip().lower() == target_spot]
    for entry in all_entries:
        print(repr(entry['photo_filename']))

    recent_entries = all_entries[-2:]
    return render_template('report.html', entries = all_entries, recent= recent_entries, spot_id=target_spot)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    base_dir = os.path.abspath(os.path.dirname(__file__))
    upload_path = os.path.join(base_dir, 'static', 'uploads')
    return send_from_directory(upload_path, filename, mimetype='image/jpeg')

if __name__ == '__main__':
    app.run(debug=True)




