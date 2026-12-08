# Main Python file

# PythonSim imports
import SimFunctions
import SimRNG
import SimClasses

# Python package imports
import math
import pandas
import numpy
from scipy import stats

## initialization and parameters
# initialize simulation
SimClasses.Clock = 0
Calendar = SimClasses.EventCalendar()

# rate parameters for arrival time (poisson)
arrival_rate = 1/18

# shape and rate parameters for service time (erlang)
forklift_service_shape = 4
forklift_service_rate = 1/40
driver_load_service_shape = 3
driver_load_service_rate = 1/12

# extra-credit: nonstationary Poisson process (NSPP) parameters
NPeriods = 9                                    # warehouse is open from 7 am - 4 pm (9 hours)
PeriodLength = 60                               # 60 minutes in an hour ("period")
ARate = [0.060555556, 0.107222222, 0.087777778, # ARate is arrival rate in trucks per minute
         0.045, 0.03, 0.049444444, 0.042777778,
         0.016666667, 0.006666667] 
MaxRate = max(ARate)                            # MaxRate is used for thinning in NSPP
USE_NSPP = False

# specify resources - no longer used since each sceanario specifies its own counts
numLoadingBays = 4
numForklifts = 2

# scenarios (number of bays, number of forklifts)
scenarios = {
   "current": (4,2),
   "scenario_a": (4, 3),    # adding a forklift
   "scenario_b": (5, 2),    # adding a loading bay
   "scenario_c": (5, 3)     # adding both
}

# simulation replications
numReps = 10
relErrorTarget = 0.05
maxReps = 100000
RunLength = NPeriods * PeriodLength

# random number streams
ArrivalStream = 1
PickupStream = 2
LoadingStream = 3

# simulation statistics trackers
TimeWaitParkingLot = SimClasses.DTStat()     # mean time truck spends in parking lot
TimeWaitForklift = SimClasses.DTStat()       # mean time a truck waits for forklift after entering loading bay

LoadingBays = SimClasses.Resource()             
LoadingBaysQueue = SimClasses.FIFOQueue()    # Trucks waiting in parking lot for loading bays
Forklifts = SimClasses.Resource()
ForkliftsQueue = SimClasses.FIFOQueue()

TimeParkingLotAvg = []
TimeWaitForkliftAvg = []

# simulation random variates
def NSPP(Stream):
    '''
    Generates next interarrival time from a nonstationary
        Poisson arrival process using thinning method
    Uses final hour's arrival rate for any possible arrivals
        that would occur after closing time 

    Input:
        Stream: integer, corresponding to random number stream

    Output: 
        nspp: float, positive, time until next nonstationary
            Poisson arrival 
    '''

    PossibleArrivalTime = SimClasses.Clock
    Ratio = 0

    while SimRNG.Uniform(0, 1, Stream) >= Ratio:
        PossibleArrivalTime += SimRNG.Expon(1.0/MaxRate, Stream)
        i = int(min(NPeriods,
            math.ceil(PossibleArrivalTime/PeriodLength)))
        Ratio = ARate[i-1]/MaxRate
    
    nspp = PossibleArrivalTime - SimClasses.Clock
    return nspp

def InterarrivalTime():
    if USE_NSPP:
        return NSPP(ArrivalStream)
    else:
        return SimRNG.Expon(1/arrival_rate, ArrivalStream)

def PickupTime():
    return SimRNG.Erlang(forklift_service_shape, 1/forklift_service_rate, PickupStream)

def LoadTime():
    return SimRNG.Erlang(driver_load_service_shape, 1/driver_load_service_rate, LoadingStream)

# simulation events
def Arrival():
    '''
    A truck arrival. Schedule the next arrival if it is
        before 4 PM. If a bay is free, the truck seizes it,
        otherwise it waits in the parking lot.
    '''
    nextArrival = InterarrivalTime()
    if SimClasses.Clock + nextArrival <= RunLength:
        SimFunctions.Schedule(Calendar, "Arrival", nextArrival)

    Truck = SimClasses.Entity()
    if LoadingBays.CurrentNumBusy < LoadingBays.NumberOfUnits:
        LoadingBays.Seize(1)
        EnterBay(Truck)
    else:
        LoadingBaysQueue.Add(Truck)

def EnterBay(Truck):
    '''
    Truck has abay already seized. Record its parking-lot
        wait. If a forklift is free, pickup starts now,
        otherwise the truck waits in the forklift queue.
    '''
    TimeWaitParkingLot.Record(SimClasses.Clock - Truck.CreateTime)
    Truck.BayTime = SimClasses.Clock
    if Forklifts.CurrentNumBusy < Forklifts.NumberOfUnits:
        Forklifts.Seize(1)
        StartPickUp(Truck)
    else:
        ForkliftsQueue.Add(Truck)

def StartPickUp(Truck):
    '''
    Forklift starts gathering the order. Record how long
        the truck waited in the bay for a forklift.
    '''
    TimeWaitForklift.Record(SimClasses.Clock - Truck.BayTime)
    SimFunctions.SchedulePlus(Calendar, "EndOfPickup", PickupTime(), Truck)

def EndOfPickup(Truck):
    '''
    Order is picked. The truck driver starts loading (truck keeps
        its bay). The forklift is immediately free for the next
        truck waiting in a bay, if any.
    '''
    SimFunctions.SchedulePlus(Calendar, "EndOfLoad", LoadTime(), Truck)

    if ForkliftsQueue.NumQueue() > 0:
        # forklift stays seized and moves to the next truck
        NextTruck = ForkliftsQueue.Remove()
        StartPickUp(NextTruck)
    else:
        Forklifts.Free(1)

def EndOfLoad(Truck):
    '''
    Truck finishes loading and leaves. Its bay goes to the next
        truck in the parking lot, if any; otherwise the bay is freed.
    '''
    if LoadingBaysQueue.NumQueue() > 0:
        # bay stays seized and is handed to the next truck
        NextTruck = LoadingBaysQueue.Remove()
        EnterBay(NextTruck)
    else:
        LoadingBays.Free(1)

# run single scenario experiment
def RunScenario(nBays, nForklifts, nReps):
    '''
    Runs nReps replications of one configuration and returns a
        DataFrame with one row of output statistics per replication.
    '''
    SimRNG.ZRNG[:] = SimRNG.InitializeRNSeed()

    results = []
    for reps in range(nReps):
        # initialize
        SimFunctions.SimFunctionsInit(Calendar)
        LoadingBays.SetUnits(nBays)
        Forklifts.SetUnits(nForklifts)
        SimFunctions.Schedule(Calendar, "Arrival", InterarrivalTime())
        SimFunctions.Schedule(Calendar, "EndSimulation", RunLength)

        # main simulation loop
        while Calendar.N() > 0:
            NextEvent = Calendar.Remove()
            SimClasses.Clock = NextEvent.EventTime

            if NextEvent.EventType == "Arrival":
                Arrival()
            elif NextEvent.EventType == "EndOfPickup":
                EndOfPickup(NextEvent.WhichObject)
            elif NextEvent.EventType == "EndOfLoad":
                EndOfLoad(NextEvent.WhichObject)
            elif NextEvent.EventType == "EndSimulation":
                break   # stop at 4 PM

        # At end of replication (4 PM), store stats
        results.append({
            "AvgNumInParkingLot": LoadingBaysQueue.Mean(),
            "AvgTimeInParkingLot": TimeWaitParkingLot.Mean(),
            "AvgWaitForForklift": TimeWaitForklift.Mean(),
            "BayUtilization": LoadingBays.Mean() / nBays,
            "ForkliftUtilization": Forklifts.Mean() / nForklifts,
            "NumInParkingLotAt4PM": LoadingBaysQueue.NumQueue(),
        })

    return pandas.DataFrame(results)

# simulation output analysis
def Summarize(df):
    '''
    Mean, 95% CI half-width (t-based), CI bounds and relative error
        for every column of a replication-output DataFrame.
    '''
    n = len(df)
    mean = df.mean()
    sd = df.std(ddof=1)
    hw = stats.t.ppf(0.975, n - 1) * sd / numpy.sqrt(n)
    relErr = hw / mean.replace(0, numpy.nan)
    return pandas.DataFrame({"Mean": mean, "HalfWidth": hw,
                             "CI_Lower": mean - hw, "CI_Upper": mean + hw,
                             "RelError": relErr, "n": n})

# determine number of replications needed for each measure
def RequiredReps(summary, n0):
    '''
    Replications needed for relative error <= RelErrorTarget on each
        measure: n = ceil(n0 * (relError / target)^2).
    '''
    ratio = (summary["RelError"] / relErrorTarget) ** 2
    return numpy.ceil(n0 * ratio).fillna(n0).clip(lower=n0).astype(int)

# run simulation experiment
if __name__ == "__main__":
    allSummaries = []
    for name, (nBays, nForklifts) in scenarios.items():
        # Step 1: pilot run
        pilot = RunScenario(nBays, nForklifts, numReps)
        need = RequiredReps(Summarize(pilot), numReps)
        nFinal = int(need.max())

        # Step 2: final run with enough replications; if the pilot
        #   underestimated n, re-estimate and rerun until target is met
        while True:
            final = RunScenario(nBays, nForklifts, nFinal)
            summary = Summarize(final)
            newN = int(RequiredReps(summary, nFinal).max())
            if newN <= nFinal or nFinal >= maxReps:
                break
            nFinal = min(newN, maxReps)
        summary.insert(0, "Scenario", name)
        allSummaries.append(summary)

        final.to_csv(f"output_{name}{'_nspp' if USE_NSPP else ''}.csv")

        print(f"\n=== {name}: {nBays} bays, {nForklifts} forklifts ===")
        print("Pilot replications needed per measure:")
        print(need.to_string())
        print(f"Final run with n = {nFinal} replications:")
        print(summary.drop(columns="Scenario").round(4).to_string())

    # simulation output
    out = pandas.concat(allSummaries)
    out.index.name = "Measure"
    out.to_csv(f"summary{'_nspp' if USE_NSPP else ''}.csv")