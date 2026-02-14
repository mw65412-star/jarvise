import pyttsx3
import schedule
import time
import numpy as np
import sounddevice as sd
import speech_recognition as sr
from datetime import datetime, timedelta
import threading
import winsound
import re
import sys

# ============================================
# CONFIGURATION
# ============================================
YOUR_NAME = "Wasiq"
ASSISTANT_NAME = "jarvis"
TITLE = "Mister"
REPEAT_EVERY = 10
MAX_ATTEMPTS = 30

# Store active reminders
active_reminders = {}
reminder_counter = 0
program_running = True
listening_mode = False

# Audio settings
SAMPLE_RATE = 16000
MIN_VOLUME = 0.5  # Minimum volume to process (ignore quiet noise)
MAX_VOLUME = 30.0  # Maximum reasonable volume
last_process_time = 0  # Track last time we processed

# ============================================
# VOICE ENGINE
# ============================================
def speak_text(text):
    """Speak text with selectable voice"""
    try:
        print(f"🔊 {ASSISTANT_NAME}: {text}")
        engine = pyttsx3.init()
        
        # Get all available voices
        voices = engine.getProperty('voices')
        
        # Print available voices (optional - remove after testing)
        print("\n🎤 Available voices:")
        for i, voice in enumerate(voices):
            print(f"  {i}: {voice.name}")
        
        # CHOOSE YOUR VOICE HERE:
        # voices[0].id = usually male (David)
        # voices[1].id = usually female (Zira)
        # voices[2].id = maybe another if available
        
        voice_index = 1  # Change this to 0, 1, or 2 to try different voices
        engine.setProperty('voice', voices[voice_index].id)
        
        # Adjust voice speed (lower = slower, deeper)
        engine.setProperty('rate', 200)  # Try 100-200 range
        
        # Volume (0.0 to 1.0)
        engine.setProperty('volume', 2.0)
        
        engine.say(text)
        engine.runAndWait()
        engine.stop()
        return True
    except Exception as e:
        print(f"❌ Speech error: {e}")
        winsound.Beep(1000, 1000)
        return False

def listen_for_sound():
    try:
        recording = sd.rec(int(3 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1)
        sd.wait()
        volume = np.sqrt(np.mean(recording**2))
        return volume > 0.5
    except:
        return False

def listen_for_speech(timeout=10):
    """Listen with dynamic timeout - waits while you're still speaking"""
    recognizer = sr.Recognizer()
    
    try:
        print(f"🎤 Listening... (max {timeout} seconds)")
        
        # Use sounddevice to record with longer duration
        duration = timeout
        recording = sd.rec(int(duration * SAMPLE_RATE), 
                          samplerate=SAMPLE_RATE, 
                          channels=1, 
                          dtype='int16')
        
        # Show countdown
        for i in range(duration, 0, -1):
            print(f"⏺️  {i} seconds left... ", end='\r')
            time.sleep(1)
        sd.wait()
        print(" " * 40, end='\r')
        
        # Check volume
        volume = np.sqrt(np.mean(recording**2))
        print(f"🎤 Volume: {volume:.2f}")
        
        if volume < MIN_VOLUME:
            print(f"⚠️ Too quiet ({volume:.2f} < {MIN_VOLUME})")
            return None
            
        audio = sr.AudioData(recording.tobytes(), SAMPLE_RATE, 2)
        text = recognizer.recognize_google(audio).lower()
        print(f"📝 Recognized: '{text}'")
        return text
        
    except sr.UnknownValueError:
        return None
    except Exception as e:
        return None

def wake_word_listener():
    """Constantly listen for wake word"""
    global listening_mode, program_running, last_process_time
    
    print(f"\n🔍 Wake word detector started - looking for '{ASSISTANT_NAME}'")
    print(f"🎚️ Volume range: {MIN_VOLUME} - {MAX_VOLUME}")
    
    consecutive_noise = 0
    
    while program_running:
        try:
            if listening_mode:
                time.sleep(0.1)
                continue
            
            # Don't process too frequently (prevent spam)
            current_time = time.time()
            if current_time - last_process_time < 2:  # Wait 2 seconds between processing
                time.sleep(0.1)
                continue
                
            # Record short sample
            recording = sd.rec(int(2 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='int16')
            sd.wait()
            
            # Check volume
            volume = np.sqrt(np.mean(recording**2))
            
            # Show volume level occasionally
            if volume > MIN_VOLUME:
                print(f"🔊 Volume: {volume:.2f}", end='\r')
            
            # Only process if volume is in reasonable range
            if MIN_VOLUME < volume < MAX_VOLUME:
                last_process_time = current_time
                consecutive_noise = 0
                
                audio = sr.AudioData(recording.tobytes(), SAMPLE_RATE, 2)
                recognizer = sr.Recognizer()
                
                try:
                    text = recognizer.recognize_google(audio).lower()
                    
                    if ASSISTANT_NAME in text:
                        print(f"\n✅✅✅ WAKE WORD DETECTED! ✅✅✅")
                        winsound.Beep(800, 500)
                        speak_text(f"Yes {TITLE} {YOUR_NAME}?")
                        listening_mode = True
                        command_listener()
                    else:
                        # Show what was heard for debugging
                        if text:
                            print(f"\n📝 Heard: '{text}' (not wake word)")
                            
                except sr.UnknownValueError:
                    # Just ignore - no speech detected
                    pass
                except Exception as e:
                    pass
            elif volume >= MAX_VOLUME:
                consecutive_noise += 1
                if consecutive_noise == 1:
                    print(f"\n⚠️ Very loud noise detected ({volume:.2f}) - check microphone")
            else:
                # Too quiet, reset counter
                consecutive_noise = 0
                    
        except Exception as e:
            print(f"❌ Wake listener error: {e}")
            time.sleep(1)

def command_listener():
    """Listen for multiple commands"""
    global listening_mode, program_running
    
    print("\n🎤 ENTERED COMMAND MODE")
    
    while listening_mode and program_running:
        print("\n🎤 Waiting for your command... (say 'goodbye' to exit)")
        
        command = listen_for_speech(timeout=10)
        
        if command:
            print(f"📝 Processing command: '{command}'")
            
            if "goodbye" in command or "bye" in command or "exit" in command:
                speak_text(f"Goodbye {TITLE} {YOUR_NAME}! Call me if you need anything.")
                listening_mode = False
                print("👋 Exiting command mode")
                break
            else:
                process_command(command)
                
                # Ask if they want more
                speak_text("Anything else?")
        else:
            # No command, but don't exit immediately - give another chance
            print("⏰ No command heard, asking again...")
            speak_text("I didn't catch that. Can you repeat?")
            
            # One more chance
            retry = listen_for_speech(timeout=3)
            if retry:
                process_command(retry)
                speak_text("Anything else?")
            else:
                speak_text("Okay, I'll be here. Say 'Jarvis' if you need me.")
                listening_mode = False
                print("💤 Going back to sleep mode")
                break

def process_command(command):
    """Process the voice command"""
    
    if not command:
        return
    
    print(f"\n🔍 Processing: '{command}'")
    
    if "remind" in command or "reminder" in command:
        task, reminder_time = parse_reminder_command(command)
        
        if task and reminder_time:
            set_voice_reminder(task, reminder_time)
        else:
            print("❌ Could not parse reminder")
            speak_text("I didn't understand. Try: remind me to call mom at 3pm")
    
    elif "list" in command and "reminder" in command:
        list_reminders()
    
    elif "test" in command:
        test_all()
    
    else:
        print(f"❌ Unknown command: '{command}'")
        speak_text("I can set reminders, list them, or run tests.")

def parse_reminder_command(text):
    """Parse natural language for reminder"""
    if not text:
        return None, None
    
    print(f"🔍 Parsing: '{text}'")
    
    text = text.replace(ASSISTANT_NAME, "").strip()
    
    # Try different patterns
    patterns = [
        (r'remind me to (.+?) at (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)', 'time'),
        (r'remind me (.+?) at (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)', 'time'),
        (r'set reminder for (.+?) at (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)', 'time'),
        (r'remind me (.+?) in (\d+)\s*minutes?', 'minutes'),
        (r'set reminder (.+?) in (\d+)\s*minutes?', 'minutes'),
        (r'(.+?) at (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)', 'time'),  # Simple fallback
    ]
    
    for pattern, type in patterns:
        match = re.search(pattern, text)
        if match:
            task = match.group(1).strip()
            time_str = match.group(2).strip()
            
            print(f"✅ Matched pattern: task='{task}', time='{time_str}'")
            
            if type == 'minutes':
                try:
                    mins = int(time_str)
                    reminder_time = datetime.now() + timedelta(minutes=mins)
                    return task, reminder_time
                except:
                    continue
            else:
                reminder_time = parse_time(time_str)
                if reminder_time:
                    return task, reminder_time
    
    print("❌ No pattern matched")
    return None, None

def parse_time(time_str):
    """Parse time string to datetime"""
    now = datetime.now()
    time_str = time_str.lower().strip()
    
    try:
        if 'am' in time_str or 'pm' in time_str:
            has_pm = 'pm' in time_str
            clean_time = time_str.replace('am', '').replace('pm', '').strip()
            
            if ':' in clean_time:
                hour, minute = map(int, clean_time.split(':'))
            else:
                hour = int(clean_time)
                minute = 0
            
            if has_pm and hour != 12:
                hour += 12
            elif not has_pm and hour == 12:
                hour = 0
            
            reminder_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            if reminder_time < now:
                reminder_time += timedelta(days=1)
            
            return reminder_time
        
        elif ':' in time_str:
            hour, minute = map(int, time_str.split(':'))
            reminder_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            if reminder_time < now:
                reminder_time += timedelta(days=1)
            
            return reminder_time
            
    except:
        return None
    
    return None

def set_voice_reminder(task, reminder_time):
    """Set reminder from voice command"""
    global reminder_counter
    
    now = datetime.now()
    delta = reminder_time - now
    minutes = int(delta.total_seconds() / 60)
    
    if minutes < 1:
        minutes = 1
    
    reminder_counter += 1
    reminder_id = reminder_counter
    active_reminders[reminder_id] = task
    
    schedule.every(minutes).minutes.do(reminder_task, task=task)
    
    time_str = reminder_time.strftime("%I:%M %p")
    speak_text(f"OK. Reminder #{reminder_id} set for {time_str}: {task}")
    print(f"\n✅ Voice reminder #{reminder_id} set for {time_str}")

def reminder_task(task):
    """Called by scheduler"""
    global reminder_counter
    reminder_counter += 1
    reminder_id = reminder_counter
    active_reminders[reminder_id] = task
    
    print(f"\n⏰ REMINDER #{reminder_id} TRIGGERED: {task}")
    
    thread = threading.Thread(target=reminder_thread, args=(task, reminder_id))
    thread.daemon = True
    thread.start()
    return True

def reminder_thread(task, reminder_id):
    """Reminder announcement thread"""
    print(f"\n{'='*60}")
    print(f"🔔 REMINDER #{reminder_id}: {task}")
    print(f"{'='*60}")
    
    attempts = 0
    completed = False
    
    while not completed and attempts < MAX_ATTEMPTS and program_running:
        winsound.Beep(1000, 500)
        time.sleep(0.5)
        
        speak_text(f"{TITLE} {YOUR_NAME}! {task}!")
        time.sleep(1)
        speak_text("Make a sound when done!")
        time.sleep(1)
        speak_text("Clap or say done")
        winsound.Beep(800, 300)
        
        heard = listen_for_sound()
        
        if heard:
            speak_text(f"Thank you! Reminder #{reminder_id} completed!")
            winsound.Beep(2000, 500)
            
            if reminder_id in active_reminders:
                del active_reminders[reminder_id]
            
            check_all_reminders_complete()
            return True
        
        attempts += 1
        if attempts < MAX_ATTEMPTS:
            print(f"⏰ Next in {REPEAT_EVERY} seconds")
            time.sleep(REPEAT_EVERY)
    
    if reminder_id in active_reminders:
        del active_reminders[reminder_id]
    check_all_reminders_complete()
    return False

def list_reminders():
    """Show all active reminders"""
    print("\n" + "="*40)
    print("📋 ACTIVE REMINDERS")
    print("="*40)
    
    if len(active_reminders) == 0:
        print("No active reminders")
        speak_text("No active reminders")
    else:
        print(f"Total: {len(active_reminders)}")
        for rid, rtask in active_reminders.items():
            print(f"   #{rid}: {rtask}")
        
        speak_text(f"You have {len(active_reminders)} active reminders")

def check_all_reminders_complete():
    """Check if all reminders are done"""
    if len(active_reminders) == 0:
        print("\n✅ ALL REMINDERS COMPLETED!")
        speak_text(f"All reminders completed! Goodbye {TITLE} {YOUR_NAME}!")
        time.sleep(3)
        sys.exit(0)

def test_all():
    """Test everything"""
    print("\n🔊 TESTING ALL SYSTEMS")
    
    # Test speaker
    print("1. Testing speaker...")
    speak_text("This is a speaker test")
    time.sleep(1)
    
    # Test microphone
    print("\n2. Testing microphone...")
    print("🎤 Please say: 'Jarvis test'")
    speak_text("Please say: Jarvis test")
    
    result = listen_for_speech(timeout=4)
    if result:
        print(f"✅ Microphone working! You said: '{result}'")
        speak_text(f"Microphone test passed!")
    else:
        print("⚠️ No speech detected")
        speak_text("Microphone test failed")
    
    print("\n✅ Test complete!")

def exit_program():
    """Exit the program"""
    global program_running
    program_running = False
    print("\n👋 EXITING...")
    speak_text(f"Goodbye {TITLE} {YOUR_NAME}!")
    time.sleep(2)
    sys.exit(0)

# ============================================
# MAIN PROGRAM
# ============================================
print("\n" + "="*60)
print(f"🎙️ VOICE ASSISTANT - {ASSISTANT_NAME.title()}")
print(f"👤 User: {TITLE} {YOUR_NAME}")
print("="*60)
print(f"✓ Say '{ASSISTANT_NAME.title()}' to wake me")
print("✓ Watch the volume meter")
print("="*60)

# Start wake word listener
wake_thread = threading.Thread(target=wake_word_listener)
wake_thread.daemon = True
wake_thread.start()

# Scheduler thread
def run_scheduler():
    while program_running:
        schedule.run_pending()
        time.sleep(1)

scheduler_thread = threading.Thread(target=run_scheduler)
scheduler_thread.daemon = True
scheduler_thread.start()

# Keep main program running
try:
    while program_running:
        time.sleep(1)
except KeyboardInterrupt:
    exit_program()