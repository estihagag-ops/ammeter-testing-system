import threading
import time
import yaml
import statistics
import uuid
import json
import os
import matplotlib.pyplot as plt
from datetime import datetime

from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter
from Ammeters.client import request_current_from_ammeter

with open("config/config.yaml") as f:
        config = yaml.safe_load(f)

def load_sampling_config():
    sampling_cfg = config['testing']['sampling']
    number_of_samples = sampling_cfg['measurements_count']
    total_duration = sampling_cfg['total_duration_seconds']
    sampling_frequency = sampling_cfg['sampling_frequency_hz']

    # Calculating the time between measurements
    if sampling_frequency:
        sampling_interval = 1 / sampling_frequency
    elif number_of_samples and total_duration:
        sampling_interval = total_duration / number_of_samples
    else:
        sampling_interval = 0.5 # default

    return number_of_samples, sampling_interval, sampling_cfg


def measure_current(ammeter_name: str) -> float:
    try:
        ammeter_cfg = config['ammeters'][ammeter_name.lower()]
        port = ammeter_cfg['port']
        command = ammeter_cfg['command'].encode('utf-8') 

        data = request_current_from_ammeter(port, command)
        return data 
    
    except Exception as e:
        print(f"Error communicating with {ammeter_name}: {e}")
        return None
        

def sample_current(ammeter_name):
    samples = []
    for i in range(number_of_samples):
        try:
            value = measure_current(ammeter_name)
            if value is not None:
                samples.append(value)
        except Exception as e:
            print(f"Error measuring {ammeter_name}: {e}")
        time.sleep(sampling_interval)
    if len(samples) < 2:
        raise ValueError(f"Not enough valid samples collected for {ammeter_name}")
    return samples


def run_greenlee_emulator():
    port = config['ammeters']['greenlee']['port']
    greenlee = GreenleeAmmeter(port)
    greenlee.start_server()

def run_entes_emulator():
    port = config['ammeters']['entes']['port']
    entes = EntesAmmeter(port)
    entes.start_server()

def run_circutor_emulator():
    port = config['ammeters']['circutor']['port']
    circutor = CircutorAmmeter(port)
    circutor.start_server()

def plot_samples(samples, ammeter_name):
    plt.figure()
    plt.plot(samples)
    plt.title(f"{ammeter_name} Current Over Time")
    plt.xlabel("Sample Number")
    plt.ylabel("Current (A)")
    plt.grid(True)
    #plt.show()
    plt.savefig(f"{ammeter_name}_plot.png")
    plt.close()

def save_results(run_id, data):
    os.makedirs("results", exist_ok=True)
    filename = f"results/test_run_{run_id}.json"
    with open(filename, "w") as f:
        json.dump(data, f, indent=4)

# Compute statistics
def compute_stats(samples):
    if len(samples) < 2:
        raise ValueError("At least 2 samples required to compute statistics")
    return {
        "mean": statistics.mean(samples),
        "median": statistics.median(samples),
        "stdev": statistics.stdev(samples),
        "min": min(samples),
        "max": max(samples)
    }

# Print statistics
def print_stats(ammeter_name: str, stats: dict):
    print(
        f"{ammeter_name} Currents - "
        f"Mean: {stats['mean']:.3f}A, "
        f"Median: {stats['median']:.3f}A, "
        f"Std Dev: {stats['stdev']:.3f}A, "
        f"Min: {stats['min']:.3f}A, "
        f"Max: {stats['max']:.3f}A"
    )

def load_all_results(folder="results"):
    if not os.path.exists(folder):
        return []
    
    results = []
    for filename in os.listdir(folder):
        if filename.endswith(".json"):
            with open(os.path.join(folder, filename), "r") as f:
                data = json.load(f)
                results.append(data)
    # sort by timestamp
    results.sort(key=lambda x: x["timestamp"])
    return results

def compare_runs(results):
    for run in results:
        print(f"Run ID: {run['run_id']}, Timestamp: {run['timestamp']}")
        for ammeter in run:
            if ammeter in ["run_id", "timestamp", "metadata"]:
                continue    
            stats = run[ammeter]
            print(
                f"  {ammeter.capitalize()} - Mean: {stats['mean']:.3f}, "
                f"Std Dev: {stats['stdev']:.3f}, Min: {stats['min']:.3f}, Max: {stats['max']:.3f}"
            )
        print("-" * 50)

if __name__ == "__main__":

    run_id = str(uuid.uuid4())
    timestamp = datetime.now().isoformat()
    # Start each ammeter in a separate thread
    threading.Thread(target=run_greenlee_emulator, daemon=True).start()
    threading.Thread(target=run_entes_emulator, daemon=True).start()
    threading.Thread(target=run_circutor_emulator, daemon=True).start()

    # This section is commented out because it shouldn't work.
    # Read the README.md file as well as the source code if you need, and fix the problem.

    # Wait for the servers to start, if you have problem restarting the servers between runs try increasing sleep time.
    time.sleep(10)
    # greenlee_value = request_current_from_ammeter(5001, b'MEASURE_GREENLEE -get_measurement')  # Request from Greenlee Ammeter
    # entes_value = request_current_from_ammeter(5002, b'MEASURE_ENTES -get_data')  # Request from ENTES Ammeter
    # circutor_values = request_current_from_ammeter(5003, b'MEASURE_CIRCUTOR -get_measurement -current')  # Request from CIRCUTOR Ammeter

    number_of_samples, sampling_interval, sampling_cfg = load_sampling_config()
    greenlee_samples = sample_current("Greenlee")
    entes_samples = sample_current("Entes")
    circutor_samples = sample_current("Circutor")

    greenlee_stats = compute_stats(greenlee_samples)
    entes_stats = compute_stats(entes_samples)
    circutor_stats = compute_stats(circutor_samples)
    print_stats("Greenlee", greenlee_stats)
    print_stats("Entes", entes_stats)
    print_stats("Circutor", circutor_stats)

    plot_samples(greenlee_samples, "Greenlee")
    plot_samples(entes_samples, "Entes")
    plot_samples(circutor_samples, "Circutor")

    # Save results
    results = {
        "run_id": run_id,
        "timestamp": timestamp,
        "metadata": sampling_cfg,
        "greenlee": {"samples": greenlee_samples, **greenlee_stats},
        "entes": {"samples": entes_samples, **entes_stats},
        "circutor": {"samples": circutor_samples, **circutor_stats},
    }
    save_results(run_id, results)
    print("Results saved successfully.")

    all_runs = load_all_results()
    compare_runs(all_runs)

