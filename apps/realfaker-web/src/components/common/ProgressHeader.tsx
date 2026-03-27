type ProgressHeaderProps = {
    progress: number;
};

function ProgressHeader({ progress }: ProgressHeaderProps) {
    return (
        <div className="flex-1">
            <div className="h-[10px] w-full rounded-full bg-[#e5e7eb]">
                <div
                    className="h-[10px] rounded-full bg-[#264653] transition-all duration-300"
                    style={{ width: `${progress}%` }}
                />
            </div>
        </div>
    );
}

export default ProgressHeader;