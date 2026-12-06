//! The parts of running the packaged API that differ by OS: its file name, how it is started,
//! and how it and the child processes it spawns (model downloads) are stopped together.

use std::process::{Child, Command};

#[cfg(unix)]
mod imp {
    use super::*;
    use std::os::unix::process::CommandExt;

    pub const API_FILE_NAME: &str = "music-recs-api";

    // Nothing to hold: the process group is identified by the child's pid.
    pub struct ProcessGuard;

    pub fn prepare_command(command: &mut Command) {
        // Its own process group, so the API and its download child processes can be stopped together.
        command.process_group(0);
    }

    pub fn guard_process_tree(_child: &Child) -> Result<ProcessGuard, String> {
        Ok(ProcessGuard)
    }

    pub fn stop_process_tree(child: &mut Child, _guard: ProcessGuard) {
        // SIGTERM to the whole group lets uvicorn shut down and takes its child processes with it.
        unsafe { libc::killpg(child.id() as i32, libc::SIGTERM) };
        let _ = child.wait();
    }
}

#[cfg(windows)]
mod imp {
    use super::*;
    use std::os::windows::{io::AsRawHandle, process::CommandExt};
    use windows_sys::Win32::Foundation::{CloseHandle, HANDLE};
    use windows_sys::Win32::System::JobObjects::{
        AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
        SetInformationJobObject, TerminateJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
    };

    pub const API_FILE_NAME: &str = "music-recs-api.exe";

    const CREATE_NO_WINDOW: u32 = 0x0800_0000;

    // A job object that kills everything in it when its last handle closes, including when the app crashes.
    pub struct ProcessGuard(HANDLE);

    // The handle is only used to terminate and close the job, which any thread may do.
    unsafe impl Send for ProcessGuard {}

    impl Drop for ProcessGuard {
        fn drop(&mut self) {
            unsafe { CloseHandle(self.0) };
        }
    }

    pub fn prepare_command(command: &mut Command) {
        // The API is a console program; without this a console window opens beside the app.
        command.creation_flags(CREATE_NO_WINDOW);
    }

    pub fn guard_process_tree(child: &Child) -> Result<ProcessGuard, String> {
        unsafe {
            let job = CreateJobObjectW(std::ptr::null(), std::ptr::null());
            if job.is_null() {
                return Err(format!("Could not create a job object: {}", std::io::Error::last_os_error()));
            }
            let guard = ProcessGuard(job);
            let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
            limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            let is_limited = SetInformationJobObject(
                job,
                JobObjectExtendedLimitInformation,
                &limits as *const _ as *const std::ffi::c_void,
                std::mem::size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
            );
            if is_limited == 0 {
                return Err(format!("Could not configure the job object: {}", std::io::Error::last_os_error()));
            }
            if AssignProcessToJobObject(job, child.as_raw_handle() as HANDLE) == 0 {
                return Err(format!("Could not add the API to the job object: {}", std::io::Error::last_os_error()));
            }
            Ok(guard)
        }
    }

    pub fn stop_process_tree(child: &mut Child, guard: ProcessGuard) {
        // Windows has no SIGTERM for a console-less process, so the whole job is terminated.
        unsafe { TerminateJobObject(guard.0, 1) };
        let _ = child.wait();
    }
}

pub use imp::{API_FILE_NAME, ProcessGuard, guard_process_tree, prepare_command, stop_process_tree};
