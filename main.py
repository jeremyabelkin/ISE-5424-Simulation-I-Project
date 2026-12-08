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
ZRNG = SimRNG.InitializeRNSeed(1206)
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

# specify resources
numLoadingBays = 4
numForklifts = 2

# scenarios (number of bays, number of forklifts)
scenarios = {
   "current": (4,2),
   "scenario_a": (4, 3),
   "scenario_b": (5, 2),
   "scenario_c": (5, 3)
}

# simulation replications
numReps = 10
RunLength = NPeriods * PeriodLength

# random number streams
ArrivalStream = 1
PickupStream = 2
LoadingStream = 3
ThinningStream = 4

# simulation statistics trackers
TimeWaitParkingLot = SimClasses.DTStat()         # mean time truck spends in parking lot
TimeWaitForklift = SimClasses.DTStat()       # mean time a truck waits for forklift after entering loading bay

LoadingBays = SimClasses.Resource()             
LoadingBaysQueue = SimClasses.FIFOQueue()       # Trucks waiting in parking lot for loading bays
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
    SimFunctions.Schedule(Calendar,"Arrival",InterarrivalTime())

    Truck = SimClasses.Entity()
    if LoadingBays.CurrentNumBusy < LoadingBays.NumberOfUnits:
        LoadingBays.Seize(1)
        EnterBay(Truck)
    else:
      LoadingBaysQueue.Add(Truck)

def EnterBay(Truck):
  TimeWaitParkingLot.Record(SimClasses.Clock - Truck.CreateTime)
  Truck.BayTime = SimClasses.Clock
  if Forklifts.CurrentNumBusy < Forklifts.NumberOfUnits:
    Forklifts.Seize(1)
    StartPickUp(Truck)
  else:
    ForkliftsQueue.Add(Truck)

def StartPickUp(Truck):
   return 1

def EndOfPickup(Truck):
   return 1

def EndOfLoad(Truck):
   return 1

# run simulation experiment
for reps in range(numReps):

   # initialization
   SimFunctions.SimFunctionsInit(Calendar)
   SimFunctions.Schedule(Calendar, "Arrival", InterarrivalTime())

   # main simulation loop
   while Calendar.N() > 0:
    NextEvent = Calendar.Remove()
    SimClasses.Clock = NextEvent.EventTime